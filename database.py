import sqlite3
import json
from datetime import datetime
from typing import Any, Dict, List

class OutlineDatabase:
    def __init__(self, db_path: str = "outline_workflow.db"):
        self.db_path = db_path
        self.init_db()

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS workflows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                raw_input TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'in_progress'
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS states (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                state_data TEXT NOT NULL,
                step_name TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS outlines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                outline TEXT NOT NULL,
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                feedback_text TEXT NOT NULL,
                decision TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS instructions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                instructions TEXT NOT NULL,
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chapters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                chapter_index INTEGER NOT NULL,
                chapter_title TEXT NOT NULL,
                chapter_content TEXT NOT NULL,
                chapter_summary TEXT,
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS book_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                feedback_text TEXT NOT NULL,
                approval_status TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS improvement_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workflow_id INTEGER NOT NULL,
                plan_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (workflow_id) REFERENCES workflows(id)
            )
        """)

        conn.commit()
        conn.close()

    def create_workflow(self, title: str, raw_input: str) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO workflows (title, raw_input) VALUES (?, ?)",
            (title, raw_input)
        )
        conn.commit()
        workflow_id = cursor.lastrowid
        conn.close()
        return workflow_id

    def save_state(self, workflow_id: int, state: Dict[str, Any], step_name: str):
        conn = self.get_connection()
        cursor = conn.cursor()
        state_json = json.dumps(state)
        cursor.execute(
            "INSERT INTO states (workflow_id, state_data, step_name) VALUES (?, ?, ?)",
            (workflow_id, state_json, step_name)
        )
        conn.commit()
        conn.close()

    def save_outline(self, workflow_id: int, outline: str, version: int = 1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO outlines (workflow_id, outline, version) VALUES (?, ?, ?)",
            (workflow_id, outline, version)
        )
        conn.commit()
        conn.close()

    def save_feedback(self, workflow_id: int, feedback: str, decision: str):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO feedback (workflow_id, feedback_text, decision) VALUES (?, ?, ?)",
            (workflow_id, feedback, decision)
        )
        conn.commit()
        conn.close()

    def save_instructions(self, workflow_id: int, instructions: str, version: int = 1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO instructions (workflow_id, instructions, version) VALUES (?, ?, ?)",
            (workflow_id, instructions, version)
        )
        conn.commit()
        conn.close()

    def get_workflow_states(self, workflow_id: int) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM states WHERE workflow_id = ? ORDER BY created_at DESC",
            (workflow_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_latest_state(self, workflow_id: int) -> Dict:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT state_data FROM states WHERE workflow_id = ? ORDER BY created_at DESC LIMIT 1",
            (workflow_id,)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return json.loads(row[0])
        return None

    def update_workflow_status(self, workflow_id: int, status: str):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE workflows SET status = ? WHERE id = ?",
            (status, workflow_id)
        )
        conn.commit()
        conn.close()

    def get_outline_count(self, workflow_id: int) -> int:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM outlines WHERE workflow_id = ?",
            (workflow_id,)
        )
        count = cursor.fetchone()[0]
        conn.close()
        return count

    def save_chapter(self, workflow_id: int, chapter_index: int, chapter_title: str, 
                     chapter_content: str, chapter_summary: str = "", version: int = 1):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO chapters 
               (workflow_id, chapter_index, chapter_title, chapter_content, chapter_summary, version) 
               VALUES (?, ?, ?, ?, ?, ?)""",
            (workflow_id, chapter_index, chapter_title, chapter_content, chapter_summary, version)
        )
        conn.commit()
        conn.close()

    def get_chapters(self, workflow_id: int) -> List[Dict]:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM chapters WHERE workflow_id = ? ORDER BY chapter_index, version DESC",
            (workflow_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

    def get_chapter(self, workflow_id: int, chapter_index: int) -> Dict:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            """SELECT * FROM chapters WHERE workflow_id = ? AND chapter_index = ? 
               ORDER BY version DESC LIMIT 1""",
            (workflow_id, chapter_index)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return dict(row)
        return None

    def update_chapter(self, workflow_id: int, chapter_index: int, chapter_content: str, 
                      chapter_summary: str = ""):
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Get the chapter to find title and current version
        chapter = self.get_chapter(workflow_id, chapter_index)
        if chapter:
            new_version = chapter['version'] + 1
            cursor.execute(
                """INSERT INTO chapters 
                   (workflow_id, chapter_index, chapter_title, chapter_content, chapter_summary, version) 
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (workflow_id, chapter_index, chapter['chapter_title'], chapter_content, 
                 chapter_summary or chapter['chapter_summary'], new_version)
            )
            conn.commit()
        conn.close()

    def save_book_feedback(self, workflow_id: int, feedback: str, approval_status: str):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO book_feedback (workflow_id, feedback_text, approval_status) VALUES (?, ?, ?)",
            (workflow_id, feedback, approval_status)
        )
        conn.commit()
        conn.close()

    def save_improvement_plan(self, workflow_id: int, plan_data: Dict):
        conn = self.get_connection()
        cursor = conn.cursor()
        plan_json = json.dumps(plan_data)
        cursor.execute(
            "INSERT INTO improvement_plans (workflow_id, plan_data) VALUES (?, ?)",
            (workflow_id, plan_json)
        )
        conn.commit()
        conn.close()

    def get_improvement_plan(self, workflow_id: int) -> Dict:
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT plan_data FROM improvement_plans WHERE workflow_id = ? ORDER BY created_at DESC LIMIT 1",
            (workflow_id,)
        )
        row = cursor.fetchone()
        conn.close()
        if row:
            return json.loads(row[0])
        return None
