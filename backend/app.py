import json
import os
import re
import tempfile
from functools import wraps
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify, request, abort, session, redirect, send_from_directory
from backend.errors import register_error_handlers
# the engine is imported inside /api/simulate only, so the rest of the app
# (which runs on mock data for now) still works if the engine cannot load

load_dotenv()

STATIC_DIR = Path(__file__).parent.parent / "web"
DATA_DIR = Path(__file__).parent.parent / "data"
USERS_FILE = DATA_DIR / "users.json"
USER_DATA_DIR = DATA_DIR / "user_data"    # one folder per login: data/user_data/<userID>/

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

#write JSON to a temp file next to the target, then rename it over the target.
#a crash in the middle leaves the old file as it was, never a half-written one
def write_json_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())       # make sure the bytes are on disk before the rename
        os.replace(tmp_name, path)     # the rename is all-or-nothing
    except BaseException:
        try:
            os.remove(tmp_name)
        except OSError:
            pass
        raise

#check the parts of a configuration the engine needs
def check_config(config):
    if not isinstance(config, dict):
        abort(400, description="Bakery configuration is required.")
    for field in ["units", "steps", "roles", "equipment", "recipes"]:
        if field not in config:
            abort(400, description="Missing configuration field: " + field)
        if not isinstance(config[field], list):
            abort(400, description="Configuration field must be a list: " + field)

#check the parts of a scenario (saved Orders) the engine needs
def check_scenario(scenario):
    if not isinstance(scenario, dict):
        abort(400, description="Scenario is required.")
    for field in ["name", "startClock", "orders", "staff", "equipment"]:
        if field not in scenario:
            abort(400, description="Missing scenario field: " + field)
    for field in ["orders", "staff", "equipment"]:
        if not isinstance(scenario[field], list):
            abort(400, description="Scenario field must be a list: " + field)
    for field in ["name", "startClock"]:
        if not isinstance(scenario[field], str):
            abort(400, description="Scenario field must be a string: " + field)

#a saved file needs a name, the Run page picks it by name
def check_name(data, what):
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        abort(400, description=what + " name is required.")
    data["name"] = data["name"].strip()

#MOCK DATA: the simulation engine is not finished yet, so every run uses
#data/eventlog.sample.json as its result. When the engine is ready, swap back to:
#    from engine.engine import run_night
#    return run_night(config, scenario, include_summary=True)
def run_engine(scenario, config):
    return read_json(DATA_DIR / "eventlog.sample.json")

SAMPLE_RUN = "sample"  #reserved name: GET /api/runs/sample shows the mock run

#a run built from the mock event log (SimReport.html with no ?run uses it)
def sample_run(user_id):
    result = read_json(DATA_DIR / "eventlog.sample.json")
    return {
        "name": "Sample run",
        "ranAt": "",
        "description": "",
        "scenario": load_scenario(user_id),
        "config": load_config(user_id),
        "startClock": result["startClock"],
        "rows": result["rows"],
        "summary": result["summary"],
    }

#this user's saved runs: data/user_data/<userID>/runs/
def user_runs_dir(user_id):
    return user_dir(user_id) / "runs"

#Saves Name
def run_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def run_file_name(name):
    slug = run_slug(name)
    if not slug:
        abort(400, description="Run name needs at least one letter or number.")
    return slug + ".json"

#names of the saved Orders (only one for now)
@app.route("/api/scenarios")
@login_required
def list_scenarios():
    return jsonify([load_scenario(session["user_id"])["name"]])

#the configurations the Run page can pick: every saved configuration,
#or the sample configuration if this user has not saved any yet
def run_configs(user_id):
    configs = read_saved_configs(user_id)
    if not configs:
        configs = [load_config(user_id)]
    return configs

#names of the configurations the Run page lists, the current one first
@app.route("/api/configs")
@login_required
def list_configs():
    user_id = session["user_id"]
    names = [config["name"] for config in run_configs(user_id)]
    current = load_config(user_id)["name"]
    if current in names:
        names.remove(current)
        names.insert(0, current)
    response = jsonify(names)
    response.headers["Cache-Control"] = "no-store"
    return response

#save this user's configuration as data/user_data/<userID>/config.json
@app.route("/api/config", methods=["PUT"])
@login_required
def save_config():
    config = request.get_json(silent=True)
    check_config(config)
    check_name(config, "Configuration")
    write_json_atomic(user_dir(session["user_id"]) / "config.json", config)
    return jsonify({"name": config["name"]})

#---------- Saved Configurations tab ----------
#every saved configuration is kept as data/user_data/<userID>/configs/<name>.json,
#so the list is still there after leaving the page or logging out

def user_configs_dir(user_id):
    return user_dir(user_id) / "configs"

def config_file_name(name):
    slug = run_slug(name)
    if not slug:
        abort(400, description="Configuration name needs at least one letter or number.")
    return slug + ".json"

#this user's saved configurations, oldest first (the order they were saved in)
def read_saved_configs(user_id):
    folder = user_configs_dir(user_id)
    if not folder.exists():
        #configs saved before this list existed: show the user's config.json
        old_save = user_dir(user_id) / "config.json"
        if old_save.exists():
            config = read_json(old_save)
            if isinstance(config.get("name"), str) and config["name"].strip():
                write_json_atomic(folder / config_file_name(config["name"]), config)
    configs = []
    if folder.exists():
        paths = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime)
        for path in paths:
            try:
                configs.append(read_json(path))
            except (OSError, ValueError):
                app.logger.warning("Skipping unreadable config file %s", path)
    return configs

@app.route("/api/saved-configs")
@login_required
def list_saved_configs():
    response = jsonify(read_saved_configs(session["user_id"]))
    response.headers["Cache-Control"] = "no-store"
    return response

#add a new saved configuration, a name already in the list is refused
@app.route("/api/saved-configs", methods=["POST"])
@login_required
def add_saved_config():
    config = request.get_json(silent=True)
    check_config(config)
    check_name(config, "Configuration")
    path = user_configs_dir(session["user_id"]) / config_file_name(config["name"])
    if path.exists():
        abort(409, description="That name is already used!")
    write_json_atomic(path, config)
    return jsonify({"name": config["name"]}), 201

#change a saved configuration (Edit can rename it)
@app.route("/api/saved-configs/<path:name>", methods=["PUT"])
@login_required
def update_saved_config(name):
    config = request.get_json(silent=True)
    check_config(config)
    check_name(config, "Configuration")
    folder = user_configs_dir(session["user_id"])
    old_path = folder / config_file_name(name)
    if not old_path.exists():
        abort(404, description="Saved configuration not found.")
    new_path = folder / config_file_name(config["name"])
    if new_path != old_path and new_path.exists():
        abort(409, description="That name is already used!")
    saved_at = old_path.stat().st_mtime
    write_json_atomic(new_path, config)
    os.utime(new_path, (saved_at, saved_at))   #keep its place in the list
    if new_path != old_path:
        old_path.unlink()
    return jsonify({"name": config["name"]})

@app.route("/api/saved-configs/<path:name>", methods=["DELETE"])
@login_required
def delete_saved_config(name):
    path = user_configs_dir(session["user_id"]) / config_file_name(name)
    if not path.exists():
        abort(404, description="Saved configuration not found.")
    path.unlink()
    return jsonify({"deleted": name})

#the sample Orders (data/scenario.sample.json), the Enter Order page starts from it
@app.route("/api/scenario/sample")
@login_required
def get_sample_scenario():
    response = jsonify(read_json(DATA_DIR / "scenario.sample.json"))
    response.headers["Cache-Control"] = "no-store"
    return response

#save this user's Orders as data/user_data/<userID>/scenario.json
@app.route("/api/scenario", methods=["PUT"])
@login_required
def save_scenario():
    scenario = request.get_json(silent=True)
    check_scenario(scenario)
    check_name(scenario, "Saved Orders")
    write_json_atomic(user_dir(session["user_id"]) / "scenario.json", scenario)
    return jsonify({"name": scenario["name"]})

#delete this user's saved Orders (data/user_data/<userID>/scenario.json),
#so the Run page goes back to the sample Orders
@app.route("/api/scenario", methods=["DELETE"])
@login_required
def clear_scenario():
    path = user_dir(session["user_id"]) / "scenario.json"
    existed = path.exists()
    if existed:
        path.unlink()
    return jsonify({"deleted": existed})

#this user's saved runs, newest first, without the event log (the dashboard uses it)
@app.route("/api/runs")
@login_required
def list_runs():
    runs = []
    folder = user_runs_dir(session["user_id"])
    if folder.exists():
        for path in folder.glob("*.json"):
            try:
                run = read_json(path)
            except (OSError, ValueError):
                app.logger.warning("Skipping unreadable run file %s", path)
                continue
            item = {
                "id": path.stem,
                "name": run.get("name", path.stem),
                "ranAt": run.get("ranAt", ""),
                "orderName": (run.get("scenario") or {}).get("name", ""),
                "configName": (run.get("config") or {}).get("name", ""),
            }
            if run.get("description"):
                item["description"] = run["description"]
            runs.append(item)
    runs.sort(key=lambda r: (r["ranAt"], r["name"]), reverse=True)
    response = jsonify(runs)
    response.headers["Cache-Control"] = "no-store"
    return response

#delete all of this user's saved runs (the Dashboard's "Clear all" button)
@app.route("/api/runs", methods=["DELETE"])
@login_required
def clear_runs():
    deleted = 0
    folder = user_runs_dir(session["user_id"])
    if folder.exists():
        for path in folder.glob("*.json"):
            path.unlink()
            deleted += 1
    return jsonify({"deleted": deleted})

#the two mock event logs the Comparison report is built from
@app.route("/api/eventlogs")
@login_required
def get_eventlogs():
    return jsonify({
        "scenario1": read_json(DATA_DIR / "eventlog.sample.json"),
        "scenario2": read_json(DATA_DIR / "eventlog-b.sample.json"),
    })

#run a simulation and save it as data/user_data/<userID>/runs/<name>.json
@app.route("/api/runs", methods=["POST"])
@login_required
def create_run():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    scenario_name = str(data.get("scenario", "")).strip()
    config_name = str(data.get("config", "")).strip()
    description = str(data.get("description") or "").strip()
    if not name:
        abort(400, description="Run name is required.")
    file_name = run_file_name(name)
    if run_slug(name) == SAMPLE_RUN:
        abort(400, description="\"sample\" is reserved, choose another run name.")

    user_id = session["user_id"]
    scenario = load_scenario(user_id)
    if scenario_name != scenario["name"]:
        abort(404, description="Saved Orders not found.")
    config = next((c for c in run_configs(user_id) if c.get("name") == config_name), None)
    if config is None:
        abort(404, description="Configuration not found.")

    result = run_engine(scenario, config)
    run = {
        "name": name,
        "ranAt": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "description": description,
        "scenario": scenario,
        "config": config,
        "startClock": result["startClock"],
        "rows": result["rows"],
        "summary": result["summary"],
    }

    write_json_atomic(user_runs_dir(user_id) / file_name, run)   # same name replaces this user's old run
    return jsonify({"name": name, "file": file_name}), 201

#send one of this user's saved runs (the Results page uses it), another user's run is a 404
@app.route("/api/runs/<path:name>")
@login_required
def get_run(name):
    if run_slug(name) == SAMPLE_RUN:
        return jsonify(sample_run(session["user_id"]))
    file_name = run_file_name(name)
    folder = user_runs_dir(session["user_id"])
    if not (folder / file_name).exists():
        abort(404, description="Run not found.")
    response = send_from_directory(folder, file_name)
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
    check_config(config)
    check_scenario(scenario)

    #run the simulation using the engine
    from engine.engine import run_night, ConfigError
    try:
        result = run_night(config, scenario, include_summary=True)
    except ConfigError as error:
        abort(400, description=str(error))

    return jsonify(result)

