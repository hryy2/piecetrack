// 自动生成,不要手改 —— 改了就不再是流水线真跑出来的结果。
//   python demo/build_demo.py <照片目录>
// 金额按示例工价表(e2e/rates.example.csv)算,不是厂里的真价。
import { ScannedPage } from '../types';

export const demoScannedPages: ScannedPage[] =
[
  {
    "pageId": "p_demo1",
    "workerId": "w_a",
    "workerName": "Worker A",
    "notebookLabel": "Worker A · 2026-03-31",
    "imageUrl": "/demo/page1.jpg",
    "schema": 5,
    "status": "flagged",
    "scannedAt": "2026-03-31 09:14",
    "rows": [
      {
        "rowId": "p_demo1_r1",
        "lineLabel": "1",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.1675,
          "w": 0.8042,
          "h": 0.0544
        },
        "fields": {
          "date": {
            "value": "2026-03-08",
            "confidence": 0.957
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "55",
            "raw": "55",
            "confidence": 0.947
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.997
          },
          "colour": {
            "value": "Navy",
            "raw": "蓝色",
            "confidence": 0.878
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "colour"
        ],
        "reviewFields": [
          "colour"
        ],
        "qty": 55,
        "rate": 1.2,
        "amount": 66.0,
        "explain": null
      },
      {
        "rowId": "p_demo1_r2",
        "lineLabel": "2",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.2219,
          "w": 0.8042,
          "h": 0.045
        },
        "fields": {
          "date": {
            "value": "2026-03-08",
            "confidence": 0.957
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "55",
            "raw": "55",
            "confidence": 0.958
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.986
          },
          "colour": {
            "value": "Khaki",
            "raw": "卡其黄",
            "confidence": 0.5
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "colour"
        ],
        "reviewFields": [
          "colour"
        ],
        "qty": 55,
        "rate": 1.2,
        "amount": 66.0,
        "explain": null
      },
      {
        "rowId": "p_demo1_r3",
        "lineLabel": "3",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.2669,
          "w": 0.8042,
          "h": 0.05
        },
        "fields": {
          "date": {
            "value": "2026-03-09",
            "confidence": 0.718
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.912
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.989
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.434
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo1_r4",
        "lineLabel": "4",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.3169,
          "w": 0.8042,
          "h": 0.0444
        },
        "fields": {
          "date": {
            "value": "2026-03-09",
            "confidence": 0.718
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "7",
            "raw": "7",
            "confidence": 0.428
          },
          "unit": {
            "value": "long pad",
            "raw": "条",
            "confidence": 0.173
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.5
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": true,
        "needsReview": [
          "date",
          "qty",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty",
          "unit"
        ],
        "qty": 7,
        "rate": 0.6,
        "amount": 0.0,
        "explain": "Struck out on the page — not paid"
      },
      {
        "rowId": "p_demo1_r5",
        "lineLabel": "5",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.3613,
          "w": 0.8042,
          "h": 0.0469
        },
        "fields": {
          "date": {
            "value": "2026-03-01",
            "confidence": 0.365
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "60",
            "raw": "60",
            "confidence": 0.745
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.991
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.475
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty"
        ],
        "qty": 60,
        "rate": 1.2,
        "amount": 72.0,
        "explain": null
      },
      {
        "rowId": "p_demo1_r6",
        "lineLabel": "6",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.4081,
          "w": 0.8042,
          "h": 0.0506
        },
        "fields": {
          "date": {
            "value": "2025-07-11",
            "confidence": 0.616
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.872
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.976
          },
          "colour": {
            "value": "灰黑黄",
            "raw": "灰黑黄",
            "confidence": 0.279
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo1_r7",
        "lineLabel": "7",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.4587,
          "w": 0.8042,
          "h": 0.0494
        },
        "fields": {
          "date": {
            "value": "2025-07-11",
            "confidence": 0.616
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "12",
            "raw": "12",
            "confidence": 0.755
          },
          "unit": {
            "value": "square pad",
            "raw": "方",
            "confidence": 0.863
          },
          "colour": {
            "value": "Khaki",
            "raw": "卡其黄",
            "confidence": 0.329
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty",
          "unit"
        ],
        "qty": 12,
        "rate": 0.3,
        "amount": 3.6,
        "explain": null
      },
      {
        "rowId": "p_demo1_r8",
        "lineLabel": "8",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.5081,
          "w": 0.8042,
          "h": 0.0506
        },
        "fields": {
          "date": {
            "value": "2025-07-11",
            "confidence": 0.616
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.875
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.965
          },
          "colour": {
            "value": "Coffee",
            "raw": "咖色",
            "confidence": 0.923
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty"
        ],
        "reviewFields": [
          "date",
          "qty"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo1_r9",
        "lineLabel": "9",
        "boundingBox": {
          "x": 0.1225,
          "y": 0.5587,
          "w": 0.8042,
          "h": 0.0488
        },
        "fields": {
          "date": {
            "value": "2025-07-11",
            "confidence": 0.616
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "57",
            "raw": "57",
            "confidence": 0.875
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.999
          },
          "colour": {
            "value": "White",
            "raw": "白色",
            "confidence": 0.514
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty"
        ],
        "qty": 57,
        "rate": 1.2,
        "amount": 68.4,
        "explain": null
      }
    ],
    "total": 470.4,
    "autoPassed": 0,
    "needsReview": 9,
    "unconfirmedRates": [
      "套",
      "方"
    ],
    "notice": "这笔账用到 2 个还没经厂里确认的单价,合计金额先别当准数 —— 改 rates.csv 的「状态」列即可",
    "demoBlurb": "A colour ledger read end to end. 15 fields cleared the review bar and all 15 are correct; 20 are flagged for a second look.",
    "demoQuality": {
      "passed": true,
      "清晰度": 379.0,
      "纸面亮度": 181.0,
      "建议": []
    },
    "demoLayout": {
      "key": "colour",
      "headerScore": 0.75
    }
  },
  {
    "pageId": "p_demo2",
    "workerId": "w_b",
    "workerName": "Worker B",
    "notebookLabel": "Worker B · 2026-03-31",
    "imageUrl": "/demo/page2.jpg",
    "schema": 5,
    "status": "flagged",
    "scannedAt": "2026-03-31 09:21",
    "rows": [
      {
        "rowId": "p_demo2_r1",
        "lineLabel": "1",
        "boundingBox": {
          "x": 0.06,
          "y": 0.1313,
          "w": 0.8658,
          "h": 0.0675
        },
        "fields": {
          "date": {
            "value": "2025-11-07",
            "confidence": 0.478
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.979
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.752
          },
          "colour": {
            "value": "Coffee",
            "raw": "咖色",
            "confidence": 0.266
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "unit"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo2_r2",
        "lineLabel": "2",
        "boundingBox": {
          "x": 0.06,
          "y": 0.1988,
          "w": 0.8658,
          "h": 0.0706
        },
        "fields": {
          "date": {
            "value": "2025-11-07",
            "confidence": 0.478
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.927
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.725
          },
          "colour": {
            "value": "Navy",
            "raw": "蓝色",
            "confidence": 0.908
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit"
        ],
        "reviewFields": [
          "date",
          "unit"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo2_r3",
        "lineLabel": "3",
        "boundingBox": {
          "x": 0.06,
          "y": 0.2694,
          "w": 0.8658,
          "h": 0.0744
        },
        "fields": {
          "date": {
            "value": "2025-11-07",
            "confidence": 0.478
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "69",
            "raw": "69",
            "confidence": 0.845
          },
          "unit": {
            "value": "long pad",
            "raw": "条",
            "confidence": 0.993
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.969
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty"
        ],
        "reviewFields": [
          "date",
          "qty"
        ],
        "qty": 69,
        "rate": 0.6,
        "amount": 41.4,
        "explain": null
      },
      {
        "rowId": "p_demo2_r4",
        "lineLabel": "4",
        "boundingBox": {
          "x": 0.06,
          "y": 0.3438,
          "w": 0.8658,
          "h": 0.0788
        },
        "fields": {
          "date": {
            "value": "2026-03-29",
            "confidence": 0.915
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "54",
            "raw": "54",
            "confidence": 0.972
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.573
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.939
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "unit"
        ],
        "reviewFields": [
          "unit"
        ],
        "qty": 54,
        "rate": 1.2,
        "amount": 64.8,
        "explain": null
      },
      {
        "rowId": "p_demo2_r5",
        "lineLabel": "5",
        "boundingBox": {
          "x": 0.06,
          "y": 0.4225,
          "w": 0.8658,
          "h": 0.0725
        },
        "fields": {
          "date": {
            "value": "2026-03-29",
            "confidence": 0.915
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "55",
            "raw": "55",
            "confidence": 0.919
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.712
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.659
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "unit"
        ],
        "qty": 55,
        "rate": 1.2,
        "amount": 66.0,
        "explain": null
      },
      {
        "rowId": "p_demo2_r6",
        "lineLabel": "6",
        "boundingBox": {
          "x": 0.06,
          "y": 0.495,
          "w": 0.8658,
          "h": 0.0756
        },
        "fields": {
          "date": {
            "value": "2026-03-03",
            "confidence": 0.572
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "38",
            "raw": "38",
            "confidence": 0.957
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.555
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.708
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "unit"
        ],
        "qty": 38,
        "rate": 1.2,
        "amount": 45.6,
        "explain": null
      },
      {
        "rowId": "p_demo2_r7",
        "lineLabel": "7",
        "boundingBox": {
          "x": 0.06,
          "y": 0.5706,
          "w": 0.8658,
          "h": 0.0694
        },
        "fields": {
          "date": {
            "value": "2025-12-30",
            "confidence": 0.478
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "64",
            "raw": "64",
            "confidence": 0.909
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.719
          },
          "colour": {
            "value": "Natural",
            "raw": "米色",
            "confidence": 0.146
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "unit"
        ],
        "qty": 64,
        "rate": 1.2,
        "amount": 76.8,
        "explain": null
      },
      {
        "rowId": "p_demo2_r8",
        "lineLabel": "8",
        "boundingBox": {
          "x": 0.06,
          "y": 0.64,
          "w": 0.8658,
          "h": 0.0681
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.455
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "51",
            "raw": "51",
            "confidence": 0.478
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.5
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.977
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit"
        ],
        "reviewFields": [
          "date",
          "qty",
          "unit"
        ],
        "qty": 51,
        "rate": 1.2,
        "amount": 61.2,
        "explain": null
      },
      {
        "rowId": "p_demo2_r9",
        "lineLabel": "9",
        "boundingBox": {
          "x": 0.06,
          "y": 0.7081,
          "w": 0.8658,
          "h": 0.0756
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.455
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "42",
            "raw": "42",
            "confidence": 0.889
          },
          "unit": {
            "value": "square pad",
            "raw": "方",
            "confidence": 0.5
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.977
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit"
        ],
        "reviewFields": [
          "date",
          "qty",
          "unit"
        ],
        "qty": 42,
        "rate": 0.3,
        "amount": 12.6,
        "explain": null
      },
      {
        "rowId": "p_demo2_r10",
        "lineLabel": "10",
        "boundingBox": {
          "x": 0.06,
          "y": 0.7837,
          "w": 0.8658,
          "h": 0.075
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.455
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "30",
            "raw": "30",
            "confidence": 0.548
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.443
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.957
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit"
        ],
        "reviewFields": [
          "date",
          "qty",
          "unit"
        ],
        "qty": 30,
        "rate": 1.2,
        "amount": 36.0,
        "explain": null
      },
      {
        "rowId": "p_demo2_r11",
        "lineLabel": "11",
        "boundingBox": {
          "x": 0.06,
          "y": 0.8588,
          "w": 0.8658,
          "h": 0.0731
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.455
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "1271",
            "raw": "1271",
            "confidence": 0.21
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.5
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.928
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit"
        ],
        "reviewFields": [
          "date",
          "qty",
          "unit"
        ],
        "qty": 1271,
        "rate": 1.2,
        "amount": 1525.2,
        "explain": null
      }
    ],
    "total": 2059.2,
    "autoPassed": 0,
    "needsReview": 11,
    "unconfirmedRates": [
      "套",
      "方",
      "条"
    ],
    "notice": "这笔账用到 3 个还没经厂里确认的单价,合计金额先别当准数 —— 改 rates.csv 的「状态」列即可",
    "demoBlurb": "Same again on another hand: 17 fields cleared, all 17 correct.",
    "demoQuality": {
      "passed": true,
      "清晰度": 222.5,
      "纸面亮度": 160.0,
      "建议": []
    },
    "demoLayout": {
      "key": "colour",
      "headerScore": 0.5
    }
  },
  {
    "pageId": "p_demo3",
    "workerId": "w_c",
    "workerName": "Worker C",
    "notebookLabel": "Worker C · 2026-03-31",
    "imageUrl": "/demo/page3.jpg",
    "schema": 5,
    "status": "flagged",
    "scannedAt": "2026-03-31 09:33",
    "rows": [
      {
        "rowId": "p_demo3_r1",
        "lineLabel": "1",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.1819,
          "w": 0.7517,
          "h": 0.0556
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.605
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "63",
            "raw": "63",
            "confidence": 0.746
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.978
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.971
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty"
        ],
        "reviewFields": [
          "date",
          "qty"
        ],
        "qty": 63,
        "rate": 1.2,
        "amount": 75.6,
        "explain": null
      },
      {
        "rowId": "p_demo3_r2",
        "lineLabel": "2",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.2375,
          "w": 0.7517,
          "h": 0.0469
        },
        "fields": {
          "date": {
            "value": "",
            "confidence": 0.605
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "4",
            "raw": "4",
            "confidence": 0.933
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.999
          },
          "colour": {
            "value": "Coffee",
            "raw": "咖色",
            "confidence": 0.821
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date"
        ],
        "qty": 4,
        "rate": 1.2,
        "amount": 4.8,
        "explain": null
      },
      {
        "rowId": "p_demo3_r3",
        "lineLabel": "3",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.2844,
          "w": 0.7517,
          "h": 0.0494
        },
        "fields": {
          "date": {
            "value": "2026-03-21",
            "confidence": 0.86
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "4",
            "raw": "4",
            "confidence": 0.286
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.998
          },
          "colour": {
            "value": "Yellow",
            "raw": "黄色",
            "confidence": 0.855
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty"
        ],
        "qty": 4,
        "rate": 1.2,
        "amount": 4.8,
        "explain": null
      },
      {
        "rowId": "p_demo3_r4",
        "lineLabel": "4",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.3337,
          "w": 0.7517,
          "h": 0.05
        },
        "fields": {
          "date": {
            "value": "2026-03-21",
            "confidence": 0.86
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "6",
            "raw": "6",
            "confidence": 0.775
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.99
          },
          "colour": {
            "value": "Pink",
            "raw": "粉色",
            "confidence": 0.875
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty"
        ],
        "qty": 6,
        "rate": 1.2,
        "amount": 7.2,
        "explain": null
      },
      {
        "rowId": "p_demo3_r5",
        "lineLabel": "5",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.3837,
          "w": 0.7517,
          "h": 0.0462
        },
        "fields": {
          "date": {
            "value": "2025-11-27",
            "confidence": 0.491
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "71",
            "raw": "71",
            "confidence": 0.98
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.489
          },
          "colour": {
            "value": "Pink",
            "raw": "粉色",
            "confidence": 0.319
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "unit"
        ],
        "qty": 71,
        "rate": 1.2,
        "amount": 85.2,
        "explain": null
      },
      {
        "rowId": "p_demo3_r6",
        "lineLabel": "6",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.43,
          "w": 0.7517,
          "h": 0.0387
        },
        "fields": {
          "date": {
            "value": "2026-03-23",
            "confidence": 0.471
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "4",
            "raw": "4",
            "confidence": 0.912
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.689
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.683
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "unit"
        ],
        "qty": 4,
        "rate": 1.2,
        "amount": 4.8,
        "explain": null
      },
      {
        "rowId": "p_demo3_r7",
        "lineLabel": "7",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.4688,
          "w": 0.7517,
          "h": 0.0525
        },
        "fields": {
          "date": {
            "value": "2026-03-04",
            "confidence": 0.703
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "42",
            "raw": "42",
            "confidence": 0.543
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.765
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.825
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty",
          "unit"
        ],
        "qty": 42,
        "rate": 1.2,
        "amount": 50.4,
        "explain": null
      },
      {
        "rowId": "p_demo3_r8",
        "lineLabel": "8",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.5212,
          "w": 0.7517,
          "h": 0.0575
        },
        "fields": {
          "date": {
            "value": "2026-03-04",
            "confidence": 0.703
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "28",
            "raw": "28",
            "confidence": 0.556
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.695
          },
          "colour": {
            "value": "Pink",
            "raw": "粉色",
            "confidence": 0.89
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty",
          "unit"
        ],
        "qty": 28,
        "rate": 1.2,
        "amount": 33.6,
        "explain": null
      },
      {
        "rowId": "p_demo3_r9",
        "lineLabel": "9",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.5787,
          "w": 0.7517,
          "h": 0.0488
        },
        "fields": {
          "date": {
            "value": "2026-03-04",
            "confidence": 0.703
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "2",
            "raw": "2",
            "confidence": 0.366
          },
          "unit": {
            "value": "square pad",
            "raw": "方",
            "confidence": 0.983
          },
          "colour": {
            "value": "Pink",
            "raw": "粉色",
            "confidence": 0.913
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty"
        ],
        "reviewFields": [
          "date",
          "qty"
        ],
        "qty": 2,
        "rate": 0.3,
        "amount": 0.6,
        "explain": null
      },
      {
        "rowId": "p_demo3_r10",
        "lineLabel": "10",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.6275,
          "w": 0.7517,
          "h": 0.0581
        },
        "fields": {
          "date": {
            "value": "2026-03-04",
            "confidence": 0.703
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "5",
            "raw": "5",
            "confidence": 0.489
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.693
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.444
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "qty",
          "unit",
          "colour"
        ],
        "reviewFields": [
          "colour",
          "date",
          "qty",
          "unit"
        ],
        "qty": 5,
        "rate": 1.2,
        "amount": 6.0,
        "explain": null
      },
      {
        "rowId": "p_demo3_r11",
        "lineLabel": "11",
        "boundingBox": {
          "x": 0.1475,
          "y": 0.6856,
          "w": 0.7517,
          "h": 0.0569
        },
        "fields": {
          "date": {
            "value": "2026-03-02",
            "confidence": 0.438
          },
          "item": {
            "value": "Car seat pad",
            "raw": "毛垫",
            "confidence": 1.0,
            "source": "page"
          },
          "qty": {
            "value": "4",
            "raw": "4",
            "confidence": 0.906
          },
          "unit": {
            "value": "set",
            "raw": "套",
            "confidence": 0.756
          },
          "colour": {
            "value": "Black",
            "raw": "黑色",
            "confidence": 0.916
          }
        },
        "notes": {
          "batch": "",
          "qc": ""
        },
        "void": false,
        "needsReview": [
          "date",
          "unit"
        ],
        "reviewFields": [
          "date",
          "unit"
        ],
        "qty": 4,
        "rate": 1.2,
        "amount": 4.8,
        "explain": null
      }
    ],
    "total": 277.8,
    "autoPassed": 0,
    "needsReview": 11,
    "unconfirmedRates": [
      "套",
      "方"
    ],
    "notice": "这笔账用到 2 个还没经厂里确认的单价,合计金额先别当准数 —— 改 rates.csv 的「状态」列即可",
    "demoBlurb": "The honest one: this is the page where wrong readings get past the confidence bar. 4 of the 15 fields that cleared it are wrong, and the photo-quality check does not catch it either — it is sharp enough, just hard. No threshold here is error-free, which is why a person still signs the page off.",
    "demoQuality": {
      "passed": true,
      "清晰度": 206.3,
      "纸面亮度": 164.0,
      "建议": []
    },
    "demoLayout": {
      "key": "colour",
      "headerScore": 0.4
    }
  }
] as unknown as ScannedPage[];
