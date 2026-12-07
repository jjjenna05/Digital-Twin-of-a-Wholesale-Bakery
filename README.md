<h1 align="center">The Digital Twin of a Wholesale Bakery</h1>
 
<p align="center">
  <a href="#features">Features</a> ·
  <a href="#project-structure">Structure</a> ·
  <a href="#tech-stack">Tech Stack</a> ·
  <a href="#data">Data</a> ·
  <a href="#flask-backend-setup">Setup</a> ·
  <a href="#timeline">Timeline</a>
</p>
 
A discrete-event simulation of a wholesale bakery’s overnight production. Enter a night’s orders, equipment, and staffing to see whether the morning deadline holds, where time goes, and how machines and workers are used. Compare "what if" scenarios, such as an added fryer or a larger account, before trying them at 5 am.
 
A simulation engine runs the night minute by minute and reports:
- whether every order met its deadline, and why any order was late
- how long each step took
- how busy each worker and machine was
 
The user can watch a 2D replay of the night, save the run, change something (an extra packer, a bigger order), run it again, and compare the two results side by side. The bakery's machines, recipes, staff roles, and layout are set in a configuration instead of being hardcoded, so the model can change as the bakery does.
 
---
 
## Team
 
| Role | Name |
|---|---|
| **Developers** | Jenna Jimenez · Nay Toe Aung · Dena Ahmadzai · Nazanin Panah · Jacky Low · Johnny Ly |
| **Client** | Sason Reza, Crazy Bakery |
 
## Features
- Configuration pages: steps, units, roles, equipment, layout, recipes, saved configurations
- Night setup: orders, staffing, equipment, stock
- Simulation with rules for batching, machine types, priority, shifts, and breaks
- Findings report, printable
- 2D replay with a timeline
- Scenario comparison
 
## Project Structure
```
Digital-Twin-of-a-Wholesale-Bakery/
├── backend/   app.py, errors.py, test_errors.py
├── engine/    engine.py
├── data/      config(mock data), scenario(mock data), eventlog(mock data), eventlog-b (mock data),
│              users.json,runs/
├── web/       one HTML/CSS/JS set per page:
│              login, dashboard, run, SimReport, replay, compare, comparisonReport,
│              input-orders, order-entry, orders, staffing, config (+ config-*.js tabs)
│              shared: style.css, nav.js, download.js, floor.js, fonts/
├── README.md
└── requirements.txt
```
 
<p align="center">
  <img width="49%" alt="User flow" src="https://github.com/user-attachments/assets/a4853715-17e1-4f79-85a4-f77ff846606f" />
  <img width="49%" alt="engine flow" src="https://github.com/user-attachments/assets/7ca2a6dc-9178-4d60-b30c-4e124aa7a3dd" />
</p>
 
## Tech Stack
 
![Frontend](https://img.shields.io/badge/Frontend-HTML%20%C2%B7%20CSS%20%C2%B7%20JavaScript-3A8B63?style=for-the-badge&labelColor=111214)
![API](https://img.shields.io/badge/API-Flask%20%C2%B7%20JSON-3A8B63?style=for-the-badge&labelColor=111214)
![Simulation](https://img.shields.io/badge/Simulation-Python%20%C2%B7%20salabim-3A8B63?style=for-the-badge&labelColor=111214)
![Storage](https://img.shields.io/badge/Storage-JSON%20files-3A8B63?style=for-the-badge&labelColor=111214)
 
## Data
The app stores its data as JSON files instead of a database. Below shows the shape of those files and how they relate.
 
```
config + scenario  ->  simulation engine (salabim)  ->  event log
event log --> 2D replay + finding report
2 saved runs (event logs) --> comparison report
```
 
- **Config**: the bakery itself (machines, roles, recipe steps, units, layout).
- **Scenario:** details that the bakery will have (orders, staff and shifts, equipment, stock already).
- **Event log:** a record of everything that happened during the night. The replay reads it directly.
- **Results:** computed once from the event log and saved with the run, so reopening a run is instant.
- **Comparison:** built from two saved results.
 
### Requirements
- Python 3.14
- Dependencies listed in `requirements.txt` (Flask, python-dotenv)
 
---
## Developer Instructions (subject to changes)
## Flask Backend Setup
 
The backend uses Python and Flask to run a local web server. Flask also serves the front-end files in web/, so there is no separate front-end server.
 
### Setup Instructions
Open a terminal in the project's root directory.
 
1. Create a virtual environment:
   - Windows: `py -m venv .venv`
   - macOS/Linux: `python3 -m venv .venv`
 
2. Activate the virtual environment:
   - Windows PowerShell: `.\.venv\Scripts\Activate.ps1`
   - macOS/Linux: `source .venv/bin/activate`
 
3. Install the required dependencies:
   `python -m pip install -r requirements.txt`
 
4. Create a `.env` file in the project root containing a secret key used to sign login sessions. Generate one with:
   `python -c "import secrets; print(secrets.token_hex(32))"`
 
   Then put it in `.env`:
```
SECRET_KEY=paste-your-generated-key-here
```
   > [!IMPORTANT]
   > The `.env` file is listed in `.gitignore` and must never be committed. Each developer creates their own.
 
5. Start the Flask server:
   `python -m flask --app backend.app run --debug`
 
6. Open http://127.0.0.1:5000/login.html in a browser.
 
To stop the server, press Ctrl+C in the terminal.
 
### Logging In
Login uses an 8-digit user ID stored in `data/users.json`. For local testing, use an ID from that file (for example `10000001`). A successful login starts a session (a signed cookie), and the dashboard checks it on load.
 
Authentication routes:
- `POST /api/login` – start a session with `{"userID": "10000001"}`
- `POST /api/logout` – end the session
- `GET /api/me` – return the logged-in user (requires a session)
 
Routes that return data should use the `@login_required` decorator in `backend/app.py`.
 
### Error Handling
The backend returns JSON error responses for HTTP errors and unexpected server errors.
 
Error response format:
```json
{
  "error": {
    "code": "error_type",
    "message": "Error description"
  }
}
```
## Deployment
![in progress](https://img.shields.io/badge/status-in%20progress-5F6670?style=flat-square&labelColor=111214)

### Testing
Run the error handler test from the project root:
`python -m backend.test_errors`
 
> [!NOTE]
> The test intentionally raises an exception to verify the 500 error handler. An error traceback in the terminal is expected.
 
> [!NOTE]
> The Flask development server is intended for local development and testing only.
 
---
 
## Timeline
We have completed the user interface and linked all pages to the appropriate route. The team will now be focusing on the simulation engine. Although the team has started coding the simulation engine we still have more to go. Once we have a solid foundation we will start testings simulations. As we write the simulation code and test simulations we will also be on the look out for bugs and be adding test files.
 
### GUI &nbsp; ![completed](https://img.shields.io/badge/status-completed-3A8B63?style=flat-square&labelColor=111214)
 
**Mock data JSON**
Sample JSON files (config, orders, saved runs) that stand in for the backend, so the pages can be built and tested before the real API exists. Each page loads its data through one function, so switching to the real routes later is a small change.
 
**Dashboard**
The home page after login. It shows the last saved runs, with links to each run's findings report, and buttons to the other main features. These pages include configuration, orders, run simulation, and compare.
 
<p align="center">
  <img width="80%" alt="dashboard" src="https://github.com/user-attachments/assets/d9a758fc-7234-47fb-8dc1-e596f8d22cfc" />
</p>
 
**Configuration customization**
Pages where the user edits the bakery's machines, staff roles, recipe steps, units, equipment, and layout, and saves named configurations to reuse.
 
<p align="center">
  <img width="80%" alt="config page" src="https://github.com/user-attachments/assets/4fc978a9-cc2a-45f1-9737-f7a079160e9b" />
</p>
 
**Input scenario/orders**
Pages for setting up one night.Tthe orders (item, quantity, deadline), staff and shifts, available equipment, and stock. A setup can be saved and run again later.
 
<p align="center">
  <img width="80%" alt="orders:scenario" src="https://github.com/user-attachments/assets/04923f09-55de-4523-9d7b-9a4689522971" />
</p>
 
**Run simulation**
The user picks a saved configuration and night setup, names the run, and starts it. The result is a 2D replay with a timeline and a findings report showing late orders, step times, and how busy each worker and machine was.
 
<p align="center">
  <img width="80%" alt="simulationrun" src="https://github.com/user-attachments/assets/f8bb9e64-d4ba-45c1-8050-d91b8d066309" />
  <img width="80%" alt="findings report" src="https://github.com/user-attachments/assets/1ab67057-2fe2-4de5-80cb-868fcbf4c7bd" />
  <img width="80%" alt="2D Replay" src="https://github.com/user-attachments/assets/6cdc2a7b-4de0-4ea2-abd0-943f6b754f7f" />
</p>
 
**Compare scenarios**
The user picks two saved runs and sees their results side by side, such as before and after adding a packer, with the changes that made the biggest difference highlighted.
 
<p align="center">
  <img width="80%" alt="comp" src="https://github.com/user-attachments/assets/137fe3f4-c094-4a4a-9750-60e3ca1ab88f" />
  <img width="80%" alt="compreport" src="https://github.com/user-attachments/assets/531aa72b-be7f-4895-8364-89b95165ced3" />
</p>
 
---
 
### Simulation Engine + Testing &nbsp; ![in progress](https://img.shields.io/badge/status-in%20progress-5F6670?style=flat-square&labelColor=111214)
 
**Simulation Rules**
The team takes turns writing and then coding the simulation. A member will write the rules on the figma while another member is coding and then once the code is completed the person writing on the figma will switch to writing the code. This is going to be the main focus of phase two.
 
<p align="center">
  <img width="80%" alt="engine rules" src="https://github.com/user-attachments/assets/b166c981-cfdc-4645-afa7-96386cc98cca" />
</p>
