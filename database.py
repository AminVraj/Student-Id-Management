
import mysql.connector
from mysql.connector import Error
from config import Config


def get_db_connection():
    """Establish connection with MySQL database."""

    print("Connecting to MySQL...")

    try:
        connection = mysql.connector.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            connection_timeout=5,
            use_pure=True
        )

        print("MySQL connection successful!")
        return connection

    except Error as e:
        print("Database Connection Error:", e)
        return None


def create_tables():
    """Create required database tables."""

    connection = get_db_connection()

    if connection is None:
        return

    cursor = connection.cursor()

    # 1. Admin Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            admin_id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(100) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 2. Student Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(150) NOT NULL,
            enrollment_number VARCHAR(50) NOT NULL UNIQUE,
            course VARCHAR(100) NOT NULL,
            department VARCHAR(100) NOT NULL,
            semester INT NOT NULL,
            dob DATE NOT NULL,
            contact VARCHAR(20) NOT NULL,
            email VARCHAR(150) NOT NULL,
            address TEXT NOT NULL,
            photo VARCHAR(255),
            id_card_generated BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ON UPDATE CURRENT_TIMESTAMP
        )
    """)

    # 3. Student Accounts Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_accounts (
            account_id INT AUTO_INCREMENT PRIMARY KEY,
            student_id INT NOT NULL UNIQUE,
            username VARCHAR(50) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            can_edit_profile BOOLEAN DEFAULT TRUE,
            profile_edit_used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY (student_id)
            REFERENCES students(student_id)
            ON DELETE CASCADE
        )
    """)

    connection.commit()
    cursor.close()
    connection.close()

    print("Database tables created successfully!")


if __name__ == "__main__":

    print("Testing database connection...")

    create_tables()

    print("Database setup completed!")
