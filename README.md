## Full setup guide (Windows, from scratch)

This guide starts from a laptop with nothing installed and ends with the GUI
running. It uses PowerShell and VS Code. The app needs a real MySQL Server.
XAMPP's "MySQL" is actually MariaDB and is not supported, so stop it before
you start (XAMPP Control Panel > MySQL > Stop), because both use port 3306.

### 1. Install Python

1. Download Python 3.12 (or any 3.9+) from https://www.python.org/downloads/
2. In the installer, tick **Add python.exe to PATH** and keep
   **tcl/tk and IDLE** ticked (the GUI needs Tkinter).
3. Check it in PowerShell:
   ```powershell
   py --version
   ```

> Do not use the Python that comes with MSYS2 or MinGW. Its `pip` fails with
> `error: externally-managed-environment`.

### 2. Download MySQL Server

1. Go to https://dev.mysql.com/downloads/mysql/
2. Choose a version (8.4 LTS or newer, such as 26.10) and the
   **Windows (x86, 64-bit), ZIP Archive**.
3. Click **No thanks, just start my download**.
4. Extract it to a short path, for example `C:\mysql-26.10.0-winx64`.

> MySQL Workbench is only a viewer. It is not the database server, so you
> still need this step even if Workbench is installed.

### 3. Initialise MySQL (Administrator PowerShell)

Open PowerShell **as Administrator** (right-click PowerShell > Run as
administrator, or run `Start-Process powershell -Verb RunAs`). The title bar
must start with **Administrator:**.

```powershell
cd C:\mysql-26.10.0-winx64\bin
.\mysqld --initialize --console
```

Near the end it prints a line like:

```
A temporary password is generated for root@localhost: Ab3#xYz...
```

Copy that temporary password. Run `--initialize` only once.

### 4. Install MySQL as a Windows service

In the same Administrator window:

```powershell
.\mysqld --install MySQL
Start-Service MySQL
Get-Service MySQL
```

The status should be **Running**. MySQL now starts automatically with Windows.

### 5. Set your own root password

```powershell
.\mysql -u root -p
```

Paste the temporary password, then at the `mysql>` prompt run (keep the
user name `root`, change only the password):

```sql
ALTER USER 'root'@'localhost' IDENTIFIED BY 'YourPassword';
exit
```

Use letters, numbers and simple symbols like `!` or `@`. Avoid quotes and spaces.

### 6. Open the project in VS Code

Clone the repository or extract the zip, for example to
`C:\COS20031\precision-sourcing-system`, then open that folder in VS Code
(File > Open Folder) and open a terminal (Terminal > New Terminal).

### 7. Create a virtual environment and install the driver

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If activation says "running scripts is disabled", run this once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

`(.venv)` appears at the start of the prompt when it is active. Then press
**Ctrl+Shift+P > Python: Select Interpreter** and pick the one with `.venv`.

### 8. Configure the database login

```powershell
copy .env.example .env
```

Open `.env` and set the password from step 5 (no quotes):

```
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=YourPassword
DB_NAME=precision_sourcing
```

`.env` is in `.gitignore`, so the password is never pushed to GitHub.

### 9. Create the database

```powershell
python setup_db.py
```

Expected output:

```
Running sql/01_schema.sql ...
Running sql/02_triggers.sql ...
Running sql/03_seed.sql ...
Running sql/05_indexes.sql ...
Wrote 2 demo export files to ...\exports
Done. Database 'precision_sourcing' is ready.
```

To delete everything and start again with fresh sample data:

```powershell
python setup_db.py --reset
```

### 10. Start the GUI

```powershell
python main.py
```

Or open `main.py` and press the Run button in VS Code.

Sign in with an employee name and the shared demo password **`Demo@2026`**:

| Name | Role |
|---|---|
| Kevin, Hassan, Hui Ming | Engineer |
| Syed | Scrum Master |
| Darryl | Project Manager |
| Nadia Lim, Farid Osman | External Auditor |

Each role sees different tabs (see "Who can do what" above).

### 11. View the data in MySQL Workbench (optional)

1. Open Workbench and add a connection to `localhost`, port `3306`, user `root`.
2. Enter the password from step 5.
3. Refresh the Schemas panel to see `precision_sourcing` and its 10 tables.
4. Open `sql/04_queries.sql` and run it to see the recursive relationship,
   self-join and recursive CTE results.
5. Open `sql/06_use_cases.sql` and run it to see the 12 use cases (UC1 to
   UC12). It changes the data, so run `python setup_db.py --reset`
   afterwards to go back to the original sample data.

### Running it again later

MySQL starts with Windows, so next time you only need:

```powershell
cd C:\COS20031\precision-sourcing-system
.\.venv\Scripts\Activate.ps1
python main.py
```

### Common errors

| Error | Cause and fix |
|---|---|
| `error: externally-managed-environment` | `pip` belongs to MSYS2/MinGW Python. Install Python from python.org and use the virtual environment (steps 1 and 7). |
| `Install/Remove of the Service Denied!` | The terminal is not Administrator. Open an Administrator PowerShell (step 3). |
| `Cannot find any service with service name 'MySQL'` | The service was not installed. Run `.\mysqld --install MySQL` as Administrator. |
| `ERROR 1820: You must reset your password` | Run `ALTER USER 'root'@'localhost' ...` first. The user must stay `root`. |
| `VCRUNTIME140.dll was not found` | Install the Microsoft Visual C++ Redistributable (x64), then run `--initialize` again. |
| `--initialize` stopped halfway | Delete the `data` folder inside the MySQL folder and run `--initialize` again. |
| `Cannot reach MySQL at 127.0.0.1:3306` | MySQL is not running. Run `Start-Service MySQL` as Administrator. |
| `MySQL rejected the login for user 'root'` | The password in `.env` does not match step 5. |
| `Database ... already has 10 tables` | It is already set up. Run `python main.py`, or `python setup_db.py --reset` to rebuild. |
| `Wrong name or password` on the login screen | Use an employee name from the table above and `Demo@2026`. |
| Port 3306 already in use | XAMPP's MySQL is running. Stop it in the XAMPP Control Panel. |

### No Administrator rights?

You can skip step 4 and run MySQL in a normal window instead:

```powershell
cd C:\mysql-26.10.0-winx64\bin
.\mysqld --console
```

Leave that window open while you use the app, because closing it stops MySQL.
Run it again after every restart.
