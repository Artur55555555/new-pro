import os
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# запуск самого приложения

app = FastAPI(
    title="TechStore Service",
    version="1.1.0",
    description="REST API для управления товарами магазина"
)

# CORS-настройки
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)



# Pydantic модели схемы

class BaseProduct(BaseModel):
    title: str
    price: float
    category: str
    details: Optional[str] = None


class ProductCreate(BaseProduct):
    pass


class Product(BaseProduct):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True



# подключение в базе

def open_connection(attempts=5, wait=1.5):
    """
    Подключение к PostgreSQL с несколькими попытками.
    """

    cfg = {
        "host": os.getenv("DB_HOST", "localhost"),
        "database": os.getenv("DB_NAME", "mydb"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
        "port": os.getenv("DB_PORT", "5432"),
        "cursor_factory": RealDictCursor
    }

    for i in range(1, attempts + 1):
        try:
            print(f"[DB] Попытка подключения {i}/{attempts}")
            conn = psycopg2.connect(**cfg)
            print("[DB] Подключено успешно")
            return conn
        except Exception as err:
            print("Ошибка:", err)
            if i == attempts:
                raise HTTPException(status_code=500, detail="Невозможно подключиться к БД")
            time.sleep(wait)


def db_conn():
    return open_connection()



# рз поля сортировки

ALLOWED_SORT = {
    "id": "id",
    "title": "title",
    "price": "price",
    "category": "category",
    "created_at": "created_at"
}



# РОУТЫ API


@app.get("/")
def index():
    return {"service": "TechStore Service API", "version": "1.1.0"}


# получить список товаром
@app.get("/items/", response_model=List[Product])
def get_items(order: str = "id", conn=Depends(db_conn)):

    if order not in ALLOWED_SORT:
        raise HTTPException(status_code=400, detail="Недопустимое поле сортировки")

    sort_column = ALLOWED_SORT[order]

    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT id, title AS name, price, category, details AS description, created_at
            FROM products
            ORDER BY {sort_column} ASC
        """)
        rows = cur.fetchall()

    return rows


# Создание нового товара
@app.post("/items/", response_model=Product)
def create_item(data: ProductCreate, conn=Depends(db_conn)):

    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO products (name, price, category, description)
            VALUES (%s, %s, %s, %s)
            RETURNING id, name AS title, price, category, description AS details, created_at
        """, (data.title, data.price, data.category, data.details))

        item = cur.fetchone()

    conn.commit()
    return item


# получить сам товар по его айди
@app.get("/items/{item_id}", response_model=Product)
def get_item(item_id: int, conn=Depends(db_conn)):

    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, name AS title, price, category, description AS details, created_at
            FROM products
            WHERE id = %s
        """, (item_id,))

        row = cur.fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Товар не найден")

    return row


# если надо обновить товар
@app.put("/items/{item_id}", response_model=Product)
def update_item(item_id: int, data: ProductCreate, conn=Depends(db_conn)):

    with conn.cursor() as cur:
        cur.execute("""
            UPDATE products
            SET name = %s, price = %s, category = %s, description = %s
            WHERE id = %s
            RETURNING id, name AS title, price, category, description AS details, created_at
        """, (data.title, data.price, data.category, data.details, item_id))

        updated = cur.fetchone()

    conn.commit()

    if not updated:
        raise HTTPException(status_code=404, detail="Товар не найден")

    return updated


# это удаление
@app.delete("/items/{item_id}")
def delete_item(item_id: int, conn=Depends(db_conn)):

    with conn.cursor() as cur:
        cur.execute("DELETE FROM products WHERE id = %s", (item_id,))

    conn.commit()
    return {"status": "ok", "message": "Успешно удалён"}


# 'это запуск'
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)