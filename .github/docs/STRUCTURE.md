[Go back to CONTRIBUTING.md](https://github.com/onesch/redwave-overlays/blob/master/.github/docs/CONTRIBUTING.md)

# Project Structure

The project is structured to clearly separate frontend and backend logic, making it easier to maintain and extend.

```shell
.
├── backend/                         # FastAPI backend logic.
│   ├── components/                  # Reusable calculations shared by the services.
│   ├── database/                    # Local JSON storage.
│   │   ├── card_desc_database.json  # Card descriptions.
│   │   ├── data_loader.py           # JSON loader utils.
│   │   └── metadata.json            # General metadata.
│   ├── routers/                     # Overlay WebSocket streams and HTML routes.
│   ├── services/                    # Overlay services and the iRacing connection.
│   ├── utils/                       # Backend utilities.
│   └── main.py                      # FastAPI entrypoint.
│
```
```shell
│
├── frontend/                        # Electron frontend app.
│   ├── ipc/                         # IPC event handlers.
│   ├── overlays/                    # Self-contained overlay frontends.
│   │   ├── shared/                  # Shared overlay base, renderer, updater, shell.
│   │   └── <overlay>/               # Feature overlay.
│   ├── static/                      # Frontend static and JavaScript.
│   ├── templates/                   # Jinja2 HTML views.
│   │   ├── base/                    # Base and shared components/templates.
│   │   └── pages/                   # Page templates.
│   ├── utils/                       # Frontend utilities.
│   ├── windows/                     # Electron windows logic.
│   │   ├── overlayWindow.js         # Utility to create overlay windows.
│   │   └── mainWindow.js            # Manage main Electron window.
│   ├── main.js                      # Electron entrypoint.
│   └── preload.js                   # Secure preload API.
│
```
```shell
│
├── .github/
│   ├── assets/                      # Images for the documentation.
│   ├── docs/                        # Project documentation.
│   └── workflows/                   # CI and release workflows.
├── tests/                           # Backend and frontend test cases.
│
├── .gitignore                       # Ignored files.
├── LICENSE                          # Project license.
├── README.md                        # Documentation.
├── package-lock.json                # Locked versions of the Node dependencies.
├── package.json                     # NPM metadata, scripts and build settings.
└── requirements.txt                 # Python dependencies (used by pip).
```
