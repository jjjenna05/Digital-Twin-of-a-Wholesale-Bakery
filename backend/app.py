import json
import os
import re
from functools import wraps
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify, request, abort, session, redirect, send_from_directory
from backend.errors import register_error_handlers
from engine.engine import run_night, ConfigError

load_dotenv()

STATIC_DIR = Path(__file__).parent.parent / "web"
DATA_DIR = Path(__file__).parent.parent / "data"
USERS_FILE = DATA_DIR / "users.json"
USER_DATA_DIR = DATA_DIR / "user_data"    # one folder per login: data/user_data/<userID>/
RUNS_DIR = DATA_DIR / "runs"

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
register_error_handlers(app)

def load_users():
    with open(USERS_FILE, encoding="utf-8") as f:
        return json.load(f)["users"]

def find_user(user_id):
    return next((u for u in load_users() if str(u["userID"]) == user_id), None)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            abort(401, description="You must be logged in.")
        return view(*args, **kwargs)
    return wrapped

def serve_protected(filename):
    if "user_id" not in session:
        return redirect("/login.html")
    response = send_from_directory(STATIC_DIR, filename)
    response.headers["Cache-Control"] = "no-store"
    return response

#every pages needs login except for the login page
@app.route("/<page>.html")
def show_page(page):
    if page == "login":
        return send_from_directory(STATIC_DIR, "login.html")
    return serve_protected(page + ".html")

#go to dashboard if logged in, otherwise login page
@app.route("/")
def home():
    if "user_id" not in session:
        return redirect("/login.html")
    return redirect("/dashboard.html")

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    user_id = str(data.get("userID", "")).strip()

    if not user_id:
        abort(400, description="User ID is required.")
    if not re.fullmatch(r"[0-9]{8}", user_id):
        abort(400, description="User ID must be exactly 8 digits.")

    user = find_user(user_id)
    if user is None:
        abort(401, description="Invalid user ID.")

    session.clear()                    # start fresh, discarding any old session
    session["user_id"] = str(user["userID"])
    return jsonify({"user": {"userID": str(user["userID"]), "name": user["name"]}})


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out."})


@app.route("/api/me")
@login_required
def me():
    user = find_user(session["user_id"])
    if user is None:                   # user was removed from users.json
        session.clear()
        abort(401, description="You must be logged in.")
    return jsonify({"user": {"userID": str(user["userID"]), "name": user["name"]}})

#send config data to config page (the user's own config, or the sample)
@app.route("/api/config")
@login_required
def get_config():
    response = jsonify(load_config(session["user_id"]))
    response.headers["Cache-Control"] = "no-store"
    return response



#run simulation

def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

#this login's own folder: data/user_data/<userID>/
#only an 8-digit ID that is in users.json is accepted, so the path can never leave data/user_data.
#reading never creates the folder; code that saves makes it (mkdir) the first time it writes.
def user_dir(user_id):
    user_id = str(user_id)
    if not re.fullmatch(r"[0-9]{8}", user_id):
        abort(400, description="Invalid user ID.")
    if find_user(user_id) is None:
        abort(401, description="Invalid user ID.")
    return USER_DATA_DIR / user_id

#the user's own file if they saved one, otherwise the shared sample
def user_file_or_sample(user_id, file_name, sample_name):
    path = user_dir(user_id) / file_name
    if not path.exists():
        path = DATA_DIR / sample_name
    return path

#saved Orders: data/user_data/<userID>/scenario.json, or the sample if it does not exist yet
def load_scenario(user_id):
    return read_json(user_file_or_sample(user_id, "scenario.json", "scenario.sample.json"))

#configuration: data/user_data/<userID>/config.json, or the sample if it does not exist yet
def load_config(user_id):
    return read_json(user_file_or_sample(user_id, "config.json", "config.sample.json"))

#engine's answer for this config and scenario
def run_engine(scenario, config):
    return run_night(config, scenario, include_summary=True)

#Saves Name
def run_file_name(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        abort(400, description="Run name needs at least one letter or number.")
    return slug + ".json"

#names of the saved Orders (only one for now)
@app.route("/api/scenarios")
@login_required
def list_scenarios():
    return jsonify([load_scenario(session["user_id"])["name"]])

#names of the saved configurations (only one for now)
@app.route("/api/configs")
@login_required
def list_configs():
    return jsonify([load_config(session["user_id"])["name"]])

#run a simulation and save it as data/runs/<name>.json
@app.route("/api/runs", methods=["POST"])
@login_required
def create_run():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    scenario_name = str(data.get("scenario", "")).strip()
    config_name = str(data.get("config", "")).strip()
    if not name:
        abort(400, description="Run name is required.")
    file_name = run_file_name(name)

    user_id = session["user_id"]
    scenario = load_scenario(user_id)
    if scenario_name != scenario["name"]:
        abort(404, description="Saved Orders not found.")
    config = load_config(user_id)
    if config_name != config["name"]:
        abort(404, description="Configuration not found.")

    result = run_engine(scenario, config)
    run = {
        "name": name,
        "ranAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "scenario": scenario,
        "config": config,
        "startClock": result["startClock"],
        "rows": result["rows"],
        "summary": result["summary"],
    }

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    with open(RUNS_DIR / file_name, "w", encoding="utf-8") as f:   # same name replaces the old run
        json.dump(run, f, indent=2)
    return jsonify({"name": name, "file": file_name}), 201

#send one saved run (the Results page uses it)
@app.route("/api/runs/<path:name>")
@login_required
def get_run(name):
    file_name = run_file_name(name)
    if not (RUNS_DIR / file_name).exists():
        abort(404, description="Run not found.")
    response = send_from_directory(RUNS_DIR, file_name)
    response.headers["Cache-Control"] = "no-store"
    return response

#run the simulation and return the event log and summary
@app.route("/api/simulate", methods=["POST"])
@login_required
def simulate():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        abort(400, description="JSON data is required.")

    config = data.get("config")
    scenario = data.get("scenario")

    if not isinstance(config, dict):
        abort(400, description="Bakery configuration is required.")

    if not isinstance(scenario, dict):
        abort(400, description="Scenario is required.")

    #check required configuration fields
    for field in ["units", "steps", "roles", "equipment", "recipes"]:
        if field not in config:
            abort(400, description="Missing configuration field: " + field)
        if not isinstance(config[field], list):
            abort(400, description="Configuration field must be a list: " + field)

    #check required scenario fields
    for field in ["name", "startClock", "orders", "staff", "equipment"]:
        if field not in scenario:
            abort(400, description="Missing scenario field: " + field)

    #check scenario field types
    for field in ["orders", "staff", "equipment"]:
        if not isinstance(scenario[field], list):
            abort(400, description="Scenario field must be a list: " + field)

    for field in ["name", "startClock"]:
        if not isinstance(scenario[field], str):
            abort(400, description="Scenario field must be a string: " + field)

    #run the simulation using the engine
    try:
        result = run_night(config, scenario, include_summary=True)
    except ConfigError as error:
        abort(400, description=str(error))

    return jsonify(result)

