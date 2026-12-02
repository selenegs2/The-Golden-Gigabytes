# The-Golden-Gigabytes

**Project Title:** Golden Pages Planner

## Project Overview:
Golden Pages Planner is a web-based planner designed to help students improve their academic performance, become more organized in their studies, and manage their time more effectively. Our platform provides students with their own dashboard to help them manage their academic responsibilities more easily.

## Main Features:
- Add, view, complete, and delete assignments
- Organize assignments by course
- Set due dates, priority levels, and estimated time for each assignment
- View upcoming deadlines and academic activities
- Access a personalized calendar 
- Prioritize assignments using AI recommendations
- Store and retrieve assignments using PostgreSQL

## Technologies Used:
- **Frontend:** HTML, CSS and JavaScript
- **Backend:** Python and Flask
- **Database:** PostgreSQL
- **AI Integration:** OpenAI API

## Required Software: 
- Git
- Python 3
- PostgreSQL


## Installation and Setup:
**1. Clone the Repository:**

```bash
git clone https://github.com/selenegs2/The-Golden-Gigabytes.git
cd The-Golden-Gigabytes
```

**2. Install Python Dependencies:**

```bash
python -m pip install -r server/requirements.txt
```
**3.Install PostgreSQL:**

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib -y
```
**4.Start PostgreSQL:**

```bash
sudo service postgresql start
```

**5.Create the Database:**

```bash
sudo runuser -u postgres -- createdb golden_pages
```

**6. Set Up the Database Tables:**

```bash
sudo runuser -u postgres -- psql -d golden_pages -v ON_ERROR_STOP=1 < database/schema.sql
```

**7. Connect to the Database:**

- Open PostgreSQL:
```bash
sudo runuser -u postgres -- psql
```

- Set a local development password:

```sql
ALTER USER postgres WITH PASSWORD 'your_local_password';
```

- Exit PostgreSQL:

```bash
 \q
 ```

 Update the password in `server/database.py` to match
your local PostgreSQL password.

**8. Create a Test User:**

```bash
sudo runuser -u postgres -- psql -d golden_pages
```

Run:
```sql
INSERT INTO users (id, username, email)
VALUES (1, 'student', 'student@example.com');

SELECT setval(pg_get_serial_sequence('users', 'id'), 1);
```
Exit PostgreSQL:

```bash
\q
```

**9. Set Up the OpenAI API Key**

Obtain an OpenAI API key and configure it as an environment variable:

```bash
export OPENAI_API_KEY="your_api_key"
```
Important: Keep your API key private and do not upload it to GitHub.

## How to Run the Application:

**1.Make sure PostgreSQL is running:**

```bash
sudo service postgresql start
```


**2. Navigate to the server directory:**

```bash
cd server
```

**3. Start the Flask server:**

```bash
python app.py
```

**4. Open the application in your browser:**
http://localhost:5000

Important: If you are using GitHub Codespaces, open port 5000 from the Ports tab and select Open in Browser.

## API Endpoints:
| Method | Endpoint | Description |
|---|---|---|
| GET | `/assignments` | Retrieve saved assignments |
| POST | `/assignments` | Create an assignment |
| PUT | `/assignments/{id}` | Update assignment completion status |
| DELETE | `/assignments/{id}` | Delete an assignment |
| POST | `/api/ai/prioritize` | Generate task prioritization recommendations |

## Testing
The following functionalities were tested:
- Creating assignments
- Retrieving saved assigments after refreshing the page
- Marking assigments as completed
- Deleting assigments permanently
- Displaying task prioritization recommendations
- Viewing assigned tasks on the calendar

## Future Work
Our team plans to expand the application's functional and technical capabilities by implementing the following features:

- Integration with external calendar applications, including Google Calendar, Apple Calendar, and Microsoft Outlook.

- Integration with university platforms such as Blackboard and Canvas through external APIs.

- Automated importing of course syllabi, assignments, and due dates.

- Collaborative calendars for classmates and group projects.

- Offline task editing and local caching.

- Automatic database synchronization when an internet connection is restored.

Through these improvements, we aim not only to enhance the application's usability, reliability, and efficiency but also to help more students take full advantage of our platform to manage their academic responsibilities more effectively.

## Team Members:
- Sevona
- Selene
- Ashly
-  Nathaniel
