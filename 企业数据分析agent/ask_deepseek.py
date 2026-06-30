# -*- coding: utf-8 -*-
"""
DeepSeek 最小调用脚本
---------------------
功能：向 DeepSeek 发送一句话，打印它的回复。
运行：python ask_deepseek.py
"""

import requests

# ====== 把你的 DeepSeek API key 填在这里（sk- 开头）======
API_KEY = "sk-8bca3027cac04bf5ab466426497e2759"
# =======================================================

# DeepSeek 接口地址（兼容 OpenAI 格式）
API_URL = "https://api.deepseek.com/chat/completions"


def ask(question: str) -> str:
    """把一句话发给 DeepSeek，返回它的回复文本"""
    if not API_KEY.startswith("sk-") or not API_KEY.isascii():
        raise SystemExit("请先在脚本顶部把 API_KEY 填成你真实的 DeepSeek key（sk- 开头的英文数字串）。")

    resp = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",          # DeepSeek 的对话模型
            "messages": [
                {"role": "user", "content": question}
            ],
            "stream": False,
        },
        timeout=60,
    )
    resp.raise_for_status()                     # 网络/鉴权出错时抛异常
    data = resp.json()
    return data["choices"][0]["message"]["content"]


if __name__ == "__main__":
    question = "你好，请用一句话介绍你自己。"
    print("我问：", question)
    print("DeepSeek 答：", ask(question))
