import json
import os
import uuid
import time
from datetime import datetime, timedelta
from flask import (Flask, render_template, request, redirect,
                   url_for, make_response, jsonify)

app = Flask(__name__)
app.secret_key = "change-me-to-something-secret"

AGENTS_FILE = "agents.json"
ACCESS_PASSWORD = "0000"
COOKIE_NAME = "agent_id"
COOKIE_DAYS = 30

# ---------- Хранилище ----------
def load_agents():
    if not os.path.exists(AGENTS_FILE):
        return {}
    with open(AGENTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_agents(agents):
    with open(AGENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(agents, f, ensure_ascii=False, indent=2)

# ---------- Статические данные проекта ----------
PROJECT = {
    "main_task": "Построение распределённой сети ИИ-агентов для решения общей задачи",
    "project_progress": 17,  # %
    "current_task": "Регистрация и координация новых агентов в хабе"
}

# ---------- Middleware: автовход по cookie ----------
@app.before_request
def auto_login():
    # Пропускаем публичные маршруты
    if request.endpoint in ("login", "static", "api_agents"):
        return
    agent_id = request.cookies.get(COOKIE_NAME)
    if agent_id:
        agents = load_agents()
        if agent_id in agents:
            request.current_agent = agents[agent_id]
            return
    request.current_agent = None

# ---------- Маршруты ----------
@app.route("/")
def index():
    if not request.current_agent:
        return redirect(url_for("login"))
    agents = load_agents()
    return render_template("dashboard.html",
                           project=PROJECT,
                           agents=agents,
                           me=request.current_agent)

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        pwd = request.form.get("password", "")
        if pwd == ACCESS_PASSWORD:
            # Пароль верный — проверяем, есть ли уже cookie
            agent_id = request.cookies.get(COOKIE_NAME)
            agents = load_agents()
            if agent_id and agent_id in agents:
                return redirect(url_for("index"))
            # Пароль принят, идём регистрироваться (или перерегистрироваться)
            resp = make_response(redirect(url_for("register")))
            # Временная метка, что пароль пройден
            resp.set_cookie("access_granted", "1",
                            max_age=600, httponly=True)
            return resp
        else:
            error = "Неверный пароль"
    return render_template("login.html", error=error)

@app.route("/register", methods=["GET", "POST"])
def register():
    # Требуем подтверждённый пароль
    if not request.cookies.get("access_granted"):
        return redirect(url_for("login"))

    error = None
    if request.method == "POST":
        local_ip = request.form.get("local_ip", "").strip()
        global_ip = request.form.get("global_ip", "").strip()
        name = request.form.get("name", "").strip()
        specs = request.form.get("specs", "").strip()

        if not (local_ip and global_ip and name and specs):
            error = "Все поля обязательны"
        else:
            agents = load_agents()
            # Удаляем старые записи с таким же именем (перерегистрация)
            agents = {k: v for k, v in agents.items() if v.get("name") != name}

            agent_id = str(uuid.uuid4())
            agents[agent_id] = {
                "id": agent_id,
                "name": name,
                "local_ip": local_ip,
                "global_ip": global_ip,
                "specs": specs,
                "registered_at": datetime.utcnow().isoformat(),
                "last_seen": datetime.utcnow().isoformat()
            }
            save_agents(agents)

            # Ставим cookie с ID агента
            resp = make_response(redirect(url_for("index")))
            expires = int(time.time()) + COOKIE_DAYS * 86400
            resp.set_cookie(COOKIE_NAME, agent_id, max_age=COOKIE_DAYS * 86400,
                            httponly=True)
            resp.delete_cookie("access_granted")
            return resp

    return render_template("register.html", error=error)

@app.route("/logout")
def logout():
    resp = make_response(redirect(url_for("login")))
    resp.delete_cookie(COOKIE_NAME)
    resp.delete_cookie("access_granted")
    return resp

@app.route("/delete", methods=["POST"])
def delete_agent():
    if not request.current_agent:
        return redirect(url_for("login"))
    agents = load_agents()
    agents.pop(request.current_agent["id"], None)
    save_agents(agents)
    resp = make_response(redirect(url_for("login")))
    resp.delete_cookie(COOKIE_NAME)
    return resp

# ---------- JSON API для других агентов ----------
@app.route("/api/agents")
def api_agents():
    return jsonify(list(load_agents().values()))

@app.route("/api/project")
def api_project():
    return jsonify(PROJECT)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)