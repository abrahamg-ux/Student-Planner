# Student Planner

A web-based student organization application built with Python, Flask, SQLite, HTML, CSS, and Bootstrap.

## Features

- Dashboard with assignment, goal, and nutrition summaries.
- Course and assignment management.
- Goal tracking with completion status.
- Food search using the USDA FoodData Central API.
- Meal planning with daily calorie, protein, and fiber totals.
- SQLite database for storing application data.

## Requirements

- Python 3
- USDA FoodData Central API key

## Installation

1. Download or clone the project.
2. Open the project folder in a terminal.
3. Create a virtual environment:

   `python -m venv venv`

4. Activate the environment:

   `venv\Scripts\activate`

5. Install dependencies:

   `pip install -r requirements.txt`

6. Create a `.env` file in the main project folder and add:

   `USDA_API_KEY=your_api_key_here`

7. Start the application:

   `python app.py`

   8. Open your browser and visit:

   [Launch Student Planner](http://127.0.0.1:5000/)

## Database

The application uses SQLite. The database is initialized automatically when the application starts.
