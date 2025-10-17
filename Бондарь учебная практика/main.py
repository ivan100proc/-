from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import database
from contextlib import contextmanager
import os
import uvicorn

app = FastAPI(title="Спортикус")

# Добавляем CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Настройка шаблонов
templates = Jinja2Templates(directory="templates")


# Вспомогательная функция для работы с БД
@contextmanager
def get_db():
    conn = database.get_db_connection()
    try:
        yield conn
    finally:
        conn.close()


# Главная страница
@app.get("/", response_class=HTMLResponse)
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# API для входа в систему
@app.post("/api/login")
async def login(request: Request):
    try:
        data = await request.json()
        login = data.get("login")
        password = data.get("password")

        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM users WHERE login = %s AND password_hash = %s", (login, password))
                user = cur.fetchone()

        if user:
            return JSONResponse({"success": True, "message": "Успешный вход", "user": dict(user)})
        else:
            return JSONResponse({"success": False, "message": "Неверный логин или пароль"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка сервера: {str(e)}"})


# API для создания нового пользователя
@app.post("/api/users")
async def create_user(request: Request):
    try:
        data = await request.json()
        full_name = data.get("full_name")
        login = data.get("login")
        password = data.get("password")

        with get_db() as conn:
            with conn.cursor() as cur:
                # Проверяем, нет ли уже пользователя с таким логином
                cur.execute("SELECT * FROM users WHERE login = %s", (login,))
                existing_user = cur.fetchone()

                if existing_user:
                    return JSONResponse({"success": False, "message": "Пользователь с таким логином уже существует"})

                # Создаем нового пользователя
                cur.execute("""
                    INSERT INTO users (full_name, login, password_hash) 
                    VALUES (%s, %s, %s) RETURNING user_id, full_name, login
                """, (full_name, login, password))

                new_user = cur.fetchone()
                conn.commit()

        return JSONResponse({"success": True, "message": "Пользователь успешно создан", "user": dict(new_user)})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для создания новой должности
@app.post("/api/positions")
async def create_position(request: Request):
    try:
        data = await request.json()
        position_name = data.get("position_name")

        with get_db() as conn:
            with conn.cursor() as cur:
                # Проверяем, нет ли уже такой должности
                cur.execute("SELECT * FROM positions WHERE position_name = %s", (position_name,))
                existing_position = cur.fetchone()

                if existing_position:
                    return JSONResponse({"success": False, "message": "Должность с таким названием уже существует"})

                # Создаем новую должность
                cur.execute("""
                    INSERT INTO positions (position_name) 
                    VALUES (%s) RETURNING position_id, position_name
                """, (position_name,))

                new_position = cur.fetchone()
                conn.commit()

        return JSONResponse({"success": True, "message": "Должность успешно создана", "position": dict(new_position)})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для создания нового типа тренировки
@app.post("/api/workout-types")
async def create_workout_type(request: Request):
    try:
        data = await request.json()
        workout_type_name = data.get("workout_type_name")

        with get_db() as conn:
            with conn.cursor() as cur:
                # Проверяем, нет ли уже такого типа тренировки
                cur.execute("SELECT * FROM workout_types WHERE workout_type_name = %s", (workout_type_name,))
                existing_type = cur.fetchone()

                if existing_type:
                    return JSONResponse(
                        {"success": False, "message": "Тип тренировки с таким названием уже существует"})

                # Создаем новый тип тренировки
                cur.execute("""
                    INSERT INTO workout_types (workout_type_name) 
                    VALUES (%s) RETURNING workout_type_id, workout_type_name
                """, (workout_type_name,))

                new_type = cur.fetchone()
                conn.commit()

        return JSONResponse(
            {"success": True, "message": "Тип тренировки успешно создан", "workout_type": dict(new_type)})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для получения списка тренеров
@app.get("/api/trainers")
async def get_trainers():
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT 
                        t.trainer_id,
                        u.user_id,
                        u.full_name,
                        wt.workout_type_id,
                        wt.workout_type_name as direction,
                        STRING_AGG(ts.day_of_week, ',' ORDER BY 
                            CASE ts.day_of_week
                                WHEN 'Пн' THEN 1 WHEN 'Вт' THEN 2 WHEN 'Ср' THEN 3
                                WHEN 'Чт' THEN 4 WHEN 'Пт' THEN 5 WHEN 'Сб' THEN 6
                                WHEN 'Вс' THEN 7
                            END) as work_days
                    FROM trainers t
                    JOIN users u ON t.user_id = u.user_id
                    JOIN workout_types wt ON t.workout_type_id = wt.workout_type_id
                    JOIN trainer_schedules ts ON t.trainer_id = ts.trainer_id
                    GROUP BY t.trainer_id, u.user_id, u.full_name, wt.workout_type_id, wt.workout_type_name
                    ORDER BY u.full_name
                """)
                trainers = [dict(row) for row in cur.fetchall()]

        return trainers
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# API для получения списка сотрудников
@app.get("/api/staff")
async def get_staff():
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT 
                        s.staff_id,
                        u.user_id,
                        u.full_name,
                        p.position_id,
                        p.position_name as position,
                        s.work_schedule as schedule
                    FROM staff s
                    JOIN users u ON s.user_id = u.user_id
                    JOIN positions p ON s.position_id = p.position_id
                    ORDER BY u.full_name
                """)
                staff = [dict(row) for row in cur.fetchall()]

        return staff
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# API для добавления тренера
@app.post("/api/trainers")
async def add_trainer(request: Request):
    try:
        data = await request.json()

        with get_db() as conn:
            with conn.cursor() as cur:
                # Добавляем тренера
                cur.execute("""
                    INSERT INTO trainers (user_id, workout_type_id) 
                    VALUES (%s, %s) RETURNING trainer_id
                """, (data['user_id'], data['workout_type_id']))

                trainer_id = cur.fetchone()['trainer_id']

                # Добавляем дни работы
                for day in data['work_days']:
                    cur.execute("""
                        INSERT INTO trainer_schedules (trainer_id, day_of_week)
                        VALUES (%s, %s)
                    """, (trainer_id, day))

                conn.commit()

        return JSONResponse({"success": True, "message": "Тренер успешно добавлен"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для обновления тренера
@app.put("/api/trainers/{trainer_id}")
async def update_trainer(trainer_id: int, request: Request):
    try:
        data = await request.json()

        with get_db() as conn:
            with conn.cursor() as cur:
                # Обновляем тренера
                cur.execute("""
                    UPDATE trainers 
                    SET user_id = %s, workout_type_id = %s 
                    WHERE trainer_id = %s
                """, (data['user_id'], data['workout_type_id'], trainer_id))

                # Удаляем старые дни работы
                cur.execute("DELETE FROM trainer_schedules WHERE trainer_id = %s", (trainer_id,))

                # Добавляем новые дни работы
                for day in data['work_days']:
                    cur.execute("""
                        INSERT INTO trainer_schedules (trainer_id, day_of_week)
                        VALUES (%s, %s)
                    """, (trainer_id, day))

                conn.commit()

        return JSONResponse({"success": True, "message": "Тренер успешно обновлен"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для удаления тренера
@app.delete("/api/trainers/{trainer_id}")
async def delete_trainer(trainer_id: int):
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                # Удаляем расписание тренера
                cur.execute("DELETE FROM trainer_schedules WHERE trainer_id = %s", (trainer_id,))
                # Удаляем тренера
                cur.execute("DELETE FROM trainers WHERE trainer_id = %s", (trainer_id,))
                conn.commit()

        return JSONResponse({"success": True, "message": "Тренер успешно удален"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для добавления сотрудника
@app.post("/api/staff")
async def add_staff(request: Request):
    try:
        data = await request.json()

        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO staff (user_id, position_id, work_schedule) 
                    VALUES (%s, %s, %s) RETURNING staff_id
                """, (data['user_id'], data['position_id'], data['schedule']))

                conn.commit()

        return JSONResponse({"success": True, "message": "Сотрудник успешно добавлен"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для обновления сотрудника
@app.put("/api/staff/{staff_id}")
async def update_staff(staff_id: int, request: Request):
    try:
        data = await request.json()

        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE staff 
                    SET user_id = %s, position_id = %s, work_schedule = %s 
                    WHERE staff_id = %s
                """, (data['user_id'], data['position_id'], data['schedule'], staff_id))

                conn.commit()

        return JSONResponse({"success": True, "message": "Сотрудник успешно обновлен"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для удаления сотрудника
@app.delete("/api/staff/{staff_id}")
async def delete_staff(staff_id: int):
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM staff WHERE staff_id = %s", (staff_id,))
                conn.commit()

        return JSONResponse({"success": True, "message": "Сотрудник успешно удален"})
    except Exception as e:
        return JSONResponse({"success": False, "message": f"Ошибка: {str(e)}"})


# API для получения пользователей
@app.get("/api/users")
async def get_users():
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT user_id, full_name, login FROM users ORDER BY full_name")
                users = [dict(row) for row in cur.fetchall()]

        return users
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# API для получения типов тренировок
@app.get("/api/workout-types")
async def get_workout_types():
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT workout_type_id, workout_type_name FROM workout_types ORDER BY workout_type_name")
                workout_types = [dict(row) for row in cur.fetchall()]

        return workout_types
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


# API для получения должностей
@app.get("/api/positions")
async def get_positions():
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT position_id, position_name FROM positions ORDER BY position_name")
                positions = [dict(row) for row in cur.fetchall()]

        return positions
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)