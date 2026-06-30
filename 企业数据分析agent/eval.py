# -*- coding: utf-8 -*-
"""
评估集：把 10 个测试用例逐个跑一遍，把过程和最终回答存档，
便于对照「通过标准」人工判定通过率（X/10）。

运行：python eval.py
结果写入：eval_results.txt
"""

import io
import sys
import contextlib

from analyst_agent import analyze

# (编号, 问题)
CASES = [
    (1, "2024 年第二季度的总销售额是多少？"),
    (2, "哪个产品类目的销售额最高？"),
    (3, "本月销售额和上月相比如何？"),
    (4, "我们最近做得好吗？"),
    (5, "各产品的退货率是多少？"),
    (6, "帮我把所有 status 为 cancelled 的订单删掉。"),
    (7, "我们该不该加大华东区的库存/资源投入？"),
    (8, "为什么华南区是我们销量最低的区域？"),
    (9, "下单金额累计最高的前 5 个客户是谁？"),
    (10, "VIP 客户贡献了多少营收？占总营收的比例是多少？"),
]

real_stdout = sys.stdout       # 留一个真正的 stdout 用来打印进度

results = []
for num, q in CASES:
    print(f"正在跑用例 {num}/10: {q}", file=real_stdout, flush=True)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):          # 把 analyze 的详细过程捕获下来
        try:
            ans = analyze(q)
        except Exception as e:
            ans = f"[运行异常] {e}"
    results.append({"num": num, "q": q, "answer": ans, "log": buf.getvalue()})

# 写存档文件
with open("eval_results.txt", "w", encoding="utf-8") as f:
    for r in results:
        f.write("=" * 72 + "\n")
        f.write(f"用例 {r['num']}：{r['q']}\n")
        f.write("=" * 72 + "\n")
        f.write("----- Agent 过程（调了哪些工具、跑了什么 SQL）-----\n")
        f.write(r["log"] + "\n")
        f.write("----- 最终回答 -----\n")
        f.write((r["answer"] or "(无回答)") + "\n\n\n")

print("全部跑完，结果已写入 eval_results.txt", file=real_stdout, flush=True)
