# -*- coding: utf-8 -*-
"""把训练好的 .pt 导成 .onnx —— 让服务不用装 torch。

为什么:torch 装出来 **1168MB**,onnxruntime **67MB**。模型本身只有
29 万参数、1.2MB,却要拖着一个比它大一千倍的运行时。免费的小机器塞不下,
而 README 里「a small model runs offline on cheap hardware」这句话,
在服务要 1GB 依赖的情况下是讲不通的 —— 导出之后它才成立。

导出的只有**前向那一步**。词表掩码、softmax、取最大值全部留在 Python 里
(见 recognise.Model):那几行是这个项目的核心,不该藏进计算图里。

⚠️ 导完必须比对,不是跑通就算数。`verify_onnx.py` 会拿真账本的字块
逐个比预测和置信度 —— 置信度直接决定哪些格子转人工,**差一点点就会
改变「谁要复核」**,那是会影响发钱的。

    python pt/bin/export_onnx.py              # 导出 zh_sup 和 en_noaug
    python pt/bin/export_onnx.py zh_sup       # 只导一个
"""
import sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT / "e2e"), str(ROOT / "seg2"), str(ROOT)]

import torch                                  # noqa: E402
from recognise import Net, SIZE               # noqa: E402
from paths import RUNS                        # noqa: E402

DEFAULT = ["zh_sup", "en_noaug"]


def export(name: str) -> pathlib.Path:
    pt = pathlib.Path(RUNS) / f"{name}.pt"
    if not pt.exists():
        sys.exit(f"找不到 {pt}")
    ck = torch.load(pt, map_location="cpu", weights_only=False)
    net = Net(len(ck["classes"]), ck["width"])
    net.load_state_dict(ck["state"])
    net.eval()

    out = pt.with_suffix(".onnx")
    # 批大小是动的:一格里有几个字就送几块,固定批会逼着调用方补零。
    torch.onnx.export(
        net, torch.zeros(1, 1, SIZE, SIZE),
        str(out), input_names=["x"], output_names=["logits"],
        dynamic_axes={"x": {0: "n"}, "logits": {0: "n"}},
        opset_version=17, do_constant_folding=True)

    # 权重合进同一个文件。torch 默认把它们甩到旁边的 .onnx.data,
    # 两个文件是部署陷阱:**只拷走 .onnx 就是个空壳**。模型才 1.2MB,
    # 没有任何理由拆开。
    import onnx
    m = onnx.load(str(out))                       # 带 external data 一起读进来
    onnx.save(m, str(out), save_as_external_data=False)
    side = out.with_suffix(".onnx.data")
    if side.exists(): side.unlink()

    # 类名表要跟着走,否则 .onnx 单独拿出来没法把下标翻回字。
    (out.with_suffix(".classes.txt")).write_text(
        "\n".join(ck["classes"]), encoding="utf-8")
    print(f"  {name}: {len(ck['classes'])} 类 -> {out.name} "
          f"({out.stat().st_size/1e6:.2f}MB) + {out.with_suffix('.classes.txt').name}")
    return out


if __name__ == "__main__":
    for n in (sys.argv[1:] or DEFAULT):
        export(n)
