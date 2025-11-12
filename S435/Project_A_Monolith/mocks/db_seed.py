# Mock DB seed for monolith
from src.tasks_service import init_db, clear_all_data, import_legacy_tasks

def seed():
    init_db()
    clear_all_data()
    import_legacy_tasks([
        {'title':'Seed Task','due':'2025-11-20T00:00:00', 'assignees':['seed']}
    ])

if __name__ == '__main__':
    seed()
