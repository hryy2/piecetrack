"""识别:字块图 -> 字符 + 置信度,再按列的词表纠错。

词表纠错是这一步的核心。每一列只允许出现它该有的字符,所以
模型的输出不是「36 类里挑一个」,而是「这一列的几个字里挑一个」——
难度差一个数量级,而且读错一两个字还能靠词表救回来。
"""
import sys, numpy as np, cv2
from pathlib import Path

# torch 只有训练和导出要用;服务跑 onnxruntime(见 Model)。
# 放进 try 是为了**让没装 torch 的机器也能起服务** —— 这正是导出 ONNX 的目的。
try:
    import torch, torch.nn as nn
except ModuleNotFoundError:
    torch = None
    class nn:  # 只为让下面 Net 的定义不报错;没有 torch 就用不到它
        Module = object

from paths import RUNS          # 路径只有 paths.py 一个出处
import os
ZH_MODEL = os.environ.get("ZH_MODEL", "zh_mild")
SIZE = 64

class Net(nn.Module):
    def __init__(self, n, w=32):
        super().__init__()
        blk = lambda i,o: nn.Sequential(
            nn.Conv2d(i,o,3,padding=1,bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
            nn.Conv2d(o,o,3,padding=1,bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
            nn.MaxPool2d(2))
        self.body = nn.Sequential(blk(1,w), blk(w,2*w), blk(2*w,4*w))
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(),
                                  nn.Dropout(0.3), nn.Linear(4*w, n))
    def forward(self,x): return self.head(self.body(x))

class Model:
    """字块图 -> 每个字的概率。

    两种后端,**算出来的东西必须一样**:

      onnx   同名 .onnx 在旁边就用它。服务只需要 onnxruntime(67MB),
             不用 torch(**1168MB**)。模型本身 29 万参数、1.2MB,
             却要拖一个比它大一千倍的运行时,小机器根本装不下 ——
             而「这东西能离线跑在便宜硬件上」是这个项目的卖点之一。
      torch  没有 .onnx 就回到 .pt。训练那边本来就要 torch。

    ⚠️ **导出的只有前向那一步。** 词表掩码、softmax、取最大值都留在下面
    这几行 Python 里,不进计算图 —— 那是这个项目的核心,
    藏进 .onnx 就没人看得见、也没法改了。
    """
    def __init__(self, path):
        path = Path(path)
        onnx_path = path.with_suffix(".onnx")
        if onnx_path.exists():
            import onnxruntime as ort
            self.backend = "onnx"
            self._sess = ort.InferenceSession(
                str(onnx_path), providers=["CPUExecutionProvider"])
            self._in = self._sess.get_inputs()[0].name
            self.classes = onnx_path.with_suffix(
                ".classes.txt").read_text(encoding="utf-8").split("\n")
        else:
            import torch
            self.backend = "torch"
            ck = torch.load(path, map_location="cpu", weights_only=False)
            self.classes = ck["classes"]
            self.net = Net(len(self.classes), ck["width"])
            self.net.load_state_dict(ck["state"]); self.net.eval()

    def _logits(self, imgs):
        """唯一一处前向。换后端只换这里,上面的词表逻辑一个字不动。"""
        x = np.stack(imgs)[:, None].astype(np.float32)
        if self.backend == "onnx":
            return self._sess.run(None, {self._in: x})[0]
        import torch
        with torch.no_grad():
            return self.net(torch.from_numpy(x)).numpy()

    def _p(self, imgs, allow):
        """logits -> 概率,词表约束**直接加在 logits 上**,不是事后过滤。
        模型在 36 类里的不确定,到了 5 类里可能就没有了。

        (原来 __call__ 和 probs 各写了一遍这段 —— 同一个事实两个出处,
         教训六。合成一处。)"""
        lo = self._logits(imgs)
        if allow:
            mask = np.full(len(self.classes), -1e9, np.float32)
            for i, c in enumerate(self.classes):
                if c in allow: mask[i] = 0.0
            lo = lo + mask
        lo = lo - lo.max(1, keepdims=True)        # 和 torch.softmax 一样先减最大值
        e = np.exp(lo, dtype=np.float32)
        return e / e.sum(1, keepdims=True)

    def __call__(self, imgs, allow=None):
        if not imgs: return []
        p = self._p(imgs, allow)
        idx = p.argmax(1)
        return [(self.classes[i], float(p[r, i])) for r, i in enumerate(idx)]

    def probs(self, imgs, allow=None):
        """每一块对每个字的概率 —— 整词打分要用,不能只拿最大的那个。"""
        if not imgs: return np.zeros((0, len(self.classes)), np.float32)
        return self._p(imgs, allow)

    def index(self, ch):
        return self.classes.index(ch) if ch in self.classes else -1

def prep(gray_crop):
    """和训练时完全一致的预处理 —— 纸面亮度和笔色都除掉,
    否则铅笔写的和马克笔写的在模型眼里是两种东西。"""
    g = gray_crop.astype(np.float32)
    if g.size == 0: return np.zeros((SIZE,SIZE), np.float32)
    paper = float(np.percentile(g, 85))
    x = np.clip(paper - g, 0, None)
    hi = float(np.percentile(x, 99.5))
    x = np.clip(x / max(hi, 1e-3), 0, 1)
    return cv2.resize(x, (SIZE,SIZE), interpolation=cv2.INTER_AREA)

def snap(text, vocab):
    """把读出来的串吸附到词表里最近的一个。
    词表里的词互相差得越远,能纠的错越多 —— 这是设计词表时的硬约束。"""
    if not text or not vocab: return text, 0
    def dist(a,b):
        d = list(range(len(b)+1))
        for i,ca in enumerate(a,1):
            prev, d[0] = d[0], i
            for j,cb in enumerate(b,1):
                prev, d[j] = d[j], min(d[j]+1, d[j-1]+1, prev+(ca!=cb))
        return d[-1]
    best = min(vocab, key=lambda v: (dist(text,v), abs(len(v)-len(text))))
    d = dist(text, best)
    # 差得太远就不要硬吸附。把一串噪声纠成一个合法的词,
    # 得到的是「看起来很确定的错答案」—— 比读不出来危险得多
    if d > max(1, len(best)//2): return text, 99
    return best, d
