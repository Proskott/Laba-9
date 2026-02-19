import psycopg2
from psycopg2 import sql
from faker import Faker
import random
from tabulate import tabulate
from datetime import timedelta

# Підключення до БД, розгорнутої в Docker
DB_PARAMS = {
    "dbname": "hotel_db",
    "user": "hotel_user",
    "password": "hotel_password",
    "host": "localhost",
    "port": "5432"
}

fake = Faker('uk_UA')

def execute_and_print(cursor, query, params=None, title=""):
    cursor.execute(query, params)
    try:
        results = cursor.fetchall()
        headers = [desc[0] for desc in cursor.description]
        print(f"\n--- {title} ---")
        print(tabulate(results, headers=headers, tablefmt="grid"))
    except psycopg2.ProgrammingError:
        print(f"\n--- {title} --- (Немає даних для відображення)")

def main():
    conn = psycopg2.connect(
    dbname="hotel_db",
    user="hotel_user",
    password="hotel_password",
    host="localhost",
    port="5432"
)
    conn.autocommit = True
    cursor = conn.cursor()

    # 1. СТВОРЕННЯ ТАБЛИЦЬ ІЗ ЗВ'ЯЗКАМИ ТА ОБМЕЖЕННЯМИ
    print("Створення таблиць...")
    
    cursor.execute("""
        DROP TABLE IF EXISTS registrations CASCADE;
        DROP TABLE IF EXISTS rooms CASCADE;
        DROP TABLE IF EXISTS guests CASCADE;

        -- Таблиця Гості
        CREATE TABLE guests (
            guest_id SERIAL PRIMARY KEY,
            last_name VARCHAR(50) NOT NULL,
            first_name VARCHAR(50) NOT NULL,
            patronymic VARCHAR(50),
            city VARCHAR(100)
        );

        -- Таблиця Номери
        CREATE TABLE rooms (
            room_no INT PRIMARY KEY CHECK (room_no > 0),
            room_count INT NOT NULL DEFAULT 1 CHECK (room_count > 0),
            floor INT NOT NULL CHECK (floor IN (1, 2, 3)),
            has_tv BOOLEAN DEFAULT FALSE,
            has_fridge BOOLEAN DEFAULT FALSE,
            capacity INT NOT NULL CHECK (capacity > 0),
            category VARCHAR(20) CHECK (category IN ('звичайний', 'полу люкс', 'люкс')),
            price_per_night DECIMAL(10, 2) NOT NULL CHECK (price_per_night > 0)
        );

        -- Таблиця Реєстрація гостей
        CREATE TABLE registrations (
            reg_id SERIAL PRIMARY KEY,
            guest_id INT REFERENCES guests(guest_id) ON DELETE CASCADE,
            arrival_date DATE NOT NULL,
            duration_days INT NOT NULL CHECK (duration_days > 0),
            room_no INT REFERENCES rooms(room_no) ON DELETE CASCADE
        );
    """)

    # 2. ЗАПОВНЕННЯ ТАБЛИЦЬ (7 гостей, 10 номерів, 3 поверхи, 10 реєстрацій)
    print("Заповнення даних...")
    
    # Генерація 7 гостей
    guests_data = []
    for _ in range(7):
        guests_data.append((fake.last_name(), fake.first_name(), fake.middle_name(), fake.city()))
    cursor.executemany("INSERT INTO guests (last_name, first_name, patronymic, city) VALUES (%s, %s, %s, %s)", guests_data)

    # Генерація 10 номерів на 3 поверхах
    rooms_data = [
        (101, 1, 1, True, False, 2, 'звичайний', 500.00),
        (102, 1, 1, False, False, 1, 'звичайний', 400.00),
        (103, 2, 1, True, True, 3, 'полу люкс', 800.00),
        (201, 1, 2, True, False, 2, 'звичайний', 550.00),
        (202, 2, 2, True, True, 2, 'полу люкс', 900.00),
        (203, 3, 2, True, True, 4, 'люкс', 1500.00),
        (204, 1, 2, False, False, 1, 'звичайний', 400.00),
        (301, 2, 3, True, True, 2, 'полу люкс', 950.00),
        (302, 3, 3, True, True, 4, 'люкс', 1600.00),
        (303, 4, 3, True, True, 5, 'люкс', 2000.00)
    ]
    cursor.executemany("""
        INSERT INTO rooms (room_no, room_count, floor, has_tv, has_fridge, capacity, category, price_per_night) 
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, rooms_data)

    # Генерація 10 реєстрацій
    cursor.execute("SELECT guest_id FROM guests;")
    guest_ids = [row[0] for row in cursor.fetchall()]
    room_nos = [r[0] for r in rooms_data]
    
    regs_data = []
    for _ in range(10):
        g_id = random.choice(guest_ids)
        r_no = random.choice(room_nos)
        arr_date = fake.date_this_year()
        dur = random.randint(1, 14)
        regs_data.append((g_id, arr_date, dur, r_no))
    cursor.executemany("INSERT INTO registrations (guest_id, arrival_date, duration_days, room_no) VALUES (%s, %s, %s, %s)", regs_data)

    # 3. ВИКОНАННЯ ЗАПИТІВ ТА ВИВЕДЕННЯ В КОНСОЛЬ
    
    # Виведення всіх даних таблиць для перевірки
    execute_and_print(cursor, "SELECT * FROM guests", title="Всі гості (Структура + Дані)")
    execute_and_print(cursor, "SELECT * FROM rooms", title="Всі номери (Структура + Дані)")
    execute_and_print(cursor, "SELECT * FROM registrations", title="Всі реєстрації (Структура + Дані)")

    # Запит 1: Відобразити всі номери в яких є телевізор
    query1 = "SELECT * FROM rooms WHERE has_tv = TRUE"
    execute_and_print(cursor, query1, title="1. Номери з телевізором")

    # Запит 2: Порахувати кінцеву дату проживання в готелі для кожного гостя
    query2 = """
        SELECT g.last_name, g.first_name, r.arrival_date, r.duration_days, 
               (r.arrival_date + r.duration_days) AS end_date 
        FROM guests g 
        JOIN registrations r ON g.guest_id = r.guest_id
    """
    execute_and_print(cursor, query2, title="2. Кінцева дата проживання (Обчислювальне поле)")

    # Запит 3: Порахувати кількість номерів кожної категорії в готелі (підсумковий запит)
    query3 = "SELECT category, COUNT(*) as rooms_count FROM rooms GROUP BY category"
    execute_and_print(cursor, query3, title="3. Кількість номерів за категоріями")

    # Запит 4: Порахувати повну вартість проживання для кожного гостя (запит з обчислювальним полем)
    query4 = """
        SELECT g.last_name, g.first_name, r.duration_days, rm.price_per_night, 
               (r.duration_days * rm.price_per_night) AS total_cost 
        FROM guests g 
        JOIN registrations r ON g.guest_id = r.guest_id 
        JOIN rooms rm ON r.room_no = rm.room_no
    """
    execute_and_print(cursor, query4, title="4. Повна вартість проживання для кожного гостя")

    # Запит 5: Порахувати кількість номерів кожної категорії на кожному поверсі (перехресний запит)
    query5 = """
        SELECT floor,
               SUM(CASE WHEN category = 'звичайний' THEN 1 ELSE 0 END) AS "звичайний",
               SUM(CASE WHEN category = 'полу люкс' THEN 1 ELSE 0 END) AS "полу люкс",
               SUM(CASE WHEN category = 'люкс' THEN 1 ELSE 0 END) AS "люкс",
               COUNT(*) AS "Всього"
        FROM rooms
        GROUP BY floor
        ORDER BY floor
    """
    execute_and_print(cursor, query5, title="5. Кількість номерів кожної категорії на кожному поверсі (Перехресний запит)")

    # Запит 6: Відобразити всіх гостей, які проживають в номерах обраної категорії (запит з параметром)
    param_category = 'полу люкс'
    query6 = """
        SELECT DISTINCT g.last_name, g.first_name, rm.category 
        FROM guests g 
        JOIN registrations r ON g.guest_id = r.guest_id 
        JOIN rooms rm ON r.room_no = rm.room_no 
        WHERE rm.category = %s 
        ORDER BY g.last_name
    """
    execute_and_print(cursor, query6, (param_category,), title=f"6. Гості в категорії '{param_category}' (Відсортовано за прізвищем)")

    cursor.close()
    conn.close()

if __name__ == "__main__":
    main()