import bcrypt
from flask_login import UserMixin
from db import query, execute


class User(UserMixin):
    def __init__(self, row):
        self.id          = row['USER_ID']
        self.email       = row['EMAIL']
        self.role        = row['ROLE']
        self.customer_id = row.get('CUSTOMER_ID')

    @property
    def is_superuser(self):
        return self.role == 'superuser'

    @property
    def is_employee(self):
        # superusers have all employee powers
        return self.role in ('employee', 'superuser')

    @property
    def is_customer(self):
        return self.role == 'customer'

    # ------------------------------------------------------------------
    @staticmethod
    def get_by_id(user_id):
        row = query(
            "SELECT * FROM NTV_USERS WHERE USER_ID = %s",
            (user_id,), one=True
        )
        return User(row) if row else None

    @staticmethod
    def get_by_email(email):
        row = query(
            "SELECT * FROM NTV_USERS WHERE EMAIL = %s",
            (email,), one=True
        )
        return User(row) if row else None

    @staticmethod
    def create(email, password, role='customer', customer_id=None):
        pw_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds=12))
        return execute(
            "INSERT INTO NTV_USERS (EMAIL, PASSWORD_HASH, ROLE, CUSTOMER_ID) VALUES (%s, %s, %s, %s)",
            (email, pw_hash.decode('utf-8'), role, customer_id)
        )

    @staticmethod
    def verify_password(email, password):
        row = query(
            "SELECT * FROM NTV_USERS WHERE EMAIL = %s",
            (email,), one=True
        )
        if not row:
            return None
        stored = row['PASSWORD_HASH'].encode('utf-8')
        if bcrypt.checkpw(password.encode('utf-8'), stored):
            return User(row)
        return None
