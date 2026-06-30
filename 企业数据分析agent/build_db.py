# -*- coding: utf-8 -*-
"""
销售数据库构建脚本
------------------
使用 SQLite 创建一个销售业务数据库，包含四张表：
    customers   客户表
    products    产品表
    orders      订单表
    order_items 订单明细表
并填充约 200 条逼真的中文测试数据。

直接运行：python build_db.py
"""

import os
import random
import sqlite3
from datetime import datetime, timedelta

# 固定随机种子，保证每次生成的数据一致、可复现
random.seed(42)

# 数据库文件路径（与本脚本同目录）
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sales.db")


def create_tables(cur):
    """创建四张表（如果已存在则先删除，方便反复运行）"""
    # 先删除旧表，保证脚本可重复执行
    for t in ("order_items", "orders", "products", "customers"):
        cur.execute(f"DROP TABLE IF EXISTS {t}")

    # 客户表
    cur.execute(
        """
        CREATE TABLE customers (
            customer_id  INTEGER PRIMARY KEY AUTOINCREMENT,  -- 客户编号
            name         TEXT    NOT NULL,                   -- 客户姓名
            gender       TEXT,                               -- 性别
            phone        TEXT,                               -- 手机号
            email        TEXT,                               -- 邮箱
            city         TEXT,                               -- 所在城市
            level        TEXT,                               -- 会员等级
            created_at   TEXT                                -- 注册时间
        )
        """
    )

    # 产品表
    cur.execute(
        """
        CREATE TABLE products (
            product_id   INTEGER PRIMARY KEY AUTOINCREMENT,  -- 产品编号
            name         TEXT    NOT NULL,                   -- 产品名称
            category     TEXT,                               -- 产品类别
            price        REAL    NOT NULL,                   -- 售价（元）
            stock        INTEGER NOT NULL,                   -- 库存数量
            created_at   TEXT                                -- 上架时间
        )
        """
    )

    # 订单表
    cur.execute(
        """
        CREATE TABLE orders (
            order_id      INTEGER PRIMARY KEY AUTOINCREMENT,  -- 订单编号
            customer_id   INTEGER NOT NULL,                   -- 下单客户（外键 -> customers）
            order_date    TEXT    NOT NULL,                   -- 下单日期
            status        TEXT,                               -- 订单状态
            payment       TEXT,                               -- 支付方式
            total_amount  REAL,                               -- 订单总金额（由明细汇总）
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
        """
    )

    # 订单明细表
    cur.execute(
        """
        CREATE TABLE order_items (
            item_id     INTEGER PRIMARY KEY AUTOINCREMENT,  -- 明细编号
            order_id    INTEGER NOT NULL,                   -- 所属订单（外键 -> orders）
            product_id  INTEGER NOT NULL,                   -- 购买产品（外键 -> products）
            quantity    INTEGER NOT NULL,                   -- 购买数量
            unit_price  REAL    NOT NULL,                   -- 成交单价
            subtotal    REAL    NOT NULL,                   -- 小计 = 数量 * 单价
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
        """
    )


# ---------- 测试数据素材 ----------

SURNAMES = list("王李张刘陈杨黄赵周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许")
GIVEN_NAMES = [
    "伟", "芳", "娜", "敏", "静", "强", "磊", "洋", "勇", "艳",
    "杰", "娟", "涛", "明", "超", "霞", "平", "刚", "桂英", "建华",
    "晓东", "海燕", "丽娟", "志强", "秀兰", "建国", "桂芳", "文博", "雨欣", "子轩",
]

CITIES = [
    "北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "西安",
    "南京", "重庆", "苏州", "天津", "长沙", "青岛", "郑州", "厦门",
]

LEVELS = ["普通会员", "银卡会员", "金卡会员", "钻石会员"]
GENDERS = ["男", "女"]
EMAIL_DOMAINS = ["qq.com", "163.com", "gmail.com", "126.com", "outlook.com"]

ORDER_STATUS = ["已完成", "已发货", "待付款", "已取消", "退款中"]
PAYMENTS = ["微信支付", "支付宝", "银行卡", "货到付款"]

# 产品库：(名称, 类别, 价格)
PRODUCT_CATALOG = [
    ("华为 Mate 60 Pro 手机", "电子数码", 6999.0),
    ("小米 14 手机", "电子数码", 3999.0),
    ("Apple AirPods Pro 耳机", "电子数码", 1899.0),
    ("联想拯救者笔记本电脑", "电子数码", 8499.0),
    ("罗技无线鼠标", "电子数码", 129.0),
    ("机械键盘 87 键", "电子数码", 359.0),
    ("大疆 Mini 4 无人机", "电子数码", 4788.0),
    ("索尼降噪耳机 WH-1000XM5", "电子数码", 2599.0),
    ("美的变频空调 1.5匹", "家用电器", 2899.0),
    ("海尔双门冰箱", "家用电器", 3299.0),
    ("格力电风扇", "家用电器", 199.0),
    ("九阳豆浆机", "家用电器", 399.0),
    ("飞利浦电动牙刷", "家用电器", 299.0),
    ("戴森吹风机", "家用电器", 2990.0),
    ("北面冲锋衣", "服装鞋帽", 1299.0),
    ("耐克运动鞋", "服装鞋帽", 699.0),
    ("优衣库纯棉T恤", "服装鞋帽", 99.0),
    ("李宁运动卫衣", "服装鞋帽", 329.0),
    ("茅台飞天 53度", "食品酒水", 2899.0),
    ("五常东北大米 10kg", "食品酒水", 89.0),
    ("三只松鼠坚果礼盒", "食品酒水", 128.0),
    ("蒙牛纯牛奶 24盒", "食品酒水", 59.0),
    ("云南普洱茶饼", "食品酒水", 268.0),
    ("乐高积木城市系列", "母婴玩具", 599.0),
    ("好奇纸尿裤 L码", "母婴玩具", 189.0),
    ("《三体》全集图书", "图书文具", 98.0),
    ("晨光中性笔 12支装", "图书文具", 25.0),
    ("宜家书桌", "家居家具", 499.0),
    ("乳胶枕头一对", "家居家具", 259.0),
    ("纯棉四件套", "家居家具", 369.0),
]


def rand_phone():
    """生成一个看起来真实的手机号"""
    prefix = random.choice(["138", "139", "150", "186", "188", "199", "135", "177"])
    return prefix + "".join(random.choices("0123456789", k=8))


def rand_datetime(start_days_ago, end_days_ago=0):
    """在过去某个区间内随机生成一个日期时间"""
    days = random.randint(end_days_ago, start_days_ago)
    dt = datetime(2025, 6, 1) - timedelta(days=days)
    dt += timedelta(hours=random.randint(0, 23), minutes=random.randint(0, 59))
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def seed_customers(cur, n=40):
    """生成 n 个客户"""
    rows = []
    used_names = set()
    for _ in range(n):
        # 避免重名
        while True:
            name = random.choice(SURNAMES) + random.choice(GIVEN_NAMES)
            if name not in used_names:
                used_names.add(name)
                break
        gender = random.choice(GENDERS)
        phone = rand_phone()
        email = "".join(random.choices("abcdefghijkmnpqrstuvwxyz0123456789", k=7)) + \
            "@" + random.choice(EMAIL_DOMAINS)
        city = random.choice(CITIES)
        level = random.choices(LEVELS, weights=[50, 30, 15, 5])[0]
        created = rand_datetime(700, 30)
        rows.append((name, gender, phone, email, city, level, created))
    cur.executemany(
        "INSERT INTO customers (name, gender, phone, email, city, level, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    return n


def seed_products(cur):
    """把产品库写入 products 表"""
    rows = []
    for name, category, price in PRODUCT_CATALOG:
        stock = random.randint(0, 500)
        created = rand_datetime(500, 60)
        rows.append((name, category, price, stock, created))
    cur.executemany(
        "INSERT INTO products (name, category, price, stock, created_at) "
        "VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    return len(rows)


def seed_orders_and_items(cur, n_customers, n_products, n_orders=70):
    """生成订单及其明细，并回填订单总金额"""
    # 取出产品价格，便于计算金额
    cur.execute("SELECT product_id, price FROM products")
    product_prices = dict(cur.fetchall())
    product_ids = list(product_prices.keys())

    total_items = 0
    for _ in range(n_orders):
        customer_id = random.randint(1, n_customers)
        order_date = rand_datetime(365, 0)
        status = random.choices(ORDER_STATUS, weights=[55, 20, 10, 10, 5])[0]
        payment = random.choice(PAYMENTS)

        # 先插入订单，金额稍后回填
        cur.execute(
            "INSERT INTO orders (customer_id, order_date, status, payment, total_amount) "
            "VALUES (?, ?, ?, ?, ?)",
            (customer_id, order_date, status, payment, 0.0),
        )
        order_id = cur.lastrowid

        # 每个订单 1~4 种商品
        n_kinds = random.randint(1, 4)
        chosen = random.sample(product_ids, n_kinds)
        order_total = 0.0
        for pid in chosen:
            qty = random.randint(1, 3)
            unit_price = product_prices[pid]
            subtotal = round(unit_price * qty, 2)
            order_total += subtotal
            cur.execute(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal) "
                "VALUES (?, ?, ?, ?, ?)",
                (order_id, pid, qty, unit_price, subtotal),
            )
            total_items += 1

        # 回填订单总金额
        cur.execute(
            "UPDATE orders SET total_amount = ? WHERE order_id = ?",
            (round(order_total, 2), order_id),
        )

    return n_orders, total_items


def main():
    conn = sqlite3.connect(DB_PATH)
    # 开启外键约束
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    create_tables(cur)
    n_cust = seed_customers(cur, n=40)
    n_prod = seed_products(cur)
    n_ord, n_items = seed_orders_and_items(cur, n_cust, n_prod, n_orders=70)

    conn.commit()

    total = n_cust + n_prod + n_ord + n_items
    print("数据库构建完成：", DB_PATH)
    print(f"  customers   客户表    ：{n_cust} 条")
    print(f"  products    产品表    ：{n_prod} 条")
    print(f"  orders      订单表    ：{n_ord} 条")
    print(f"  order_items 订单明细表：{n_items} 条")
    print(f"  合计：{total} 条记录")

    conn.close()


if __name__ == "__main__":
    main()
