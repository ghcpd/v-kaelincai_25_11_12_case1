import os
import sqlite3
from flask import Flask, request, jsonify
from repositories.task_repo import TaskRepository
from services.task_service import TaskService
from scheduler.scheduler import Scheduler

app = Flask(__name__)

DB_PATH = os.environ.get('PROJECT_B_DB', os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'tasks_b.db'))

repo = TaskRepository(DB_PATH)
repo.init_db()
service = TaskService(repo)

scheduler = Scheduler(repo)
scheduler.start()

@app.route('/tasks', methods=['POST'])
def create_task():
    try:
        payload = request.get_json() or {}
        if not payload.get('title'):
            return jsonify({'error': 'title required'}), 400
        tid = service.create_task(payload)
        return jsonify({'id': tid}), 201
    except sqlite3.OperationalError:
        return jsonify({'error': 'db unavailable'}), 503
    except Exception as e:
        print('create_task error', e)
        return jsonify({'error': 'internal'}), 500

@app.route('/tasks/<int:task_id>', methods=['GET'])
def get_task(task_id: int):
    try:
        task = service.get_task(task_id)
        if not task:
            return jsonify({'error': 'not found'}), 404
        return jsonify(task), 200
    except sqlite3.OperationalError:
        return jsonify({'error': 'db unavailable'}), 503
    except Exception as e:
        print('get_task error', e)
        return jsonify({'error': 'internal'}), 500

@app.route('/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id: int):
    try:
        payload = request.get_json() or {}
        ok = service.update_task(task_id, payload)
        if not ok:
            return jsonify({'error': 'not found'}), 404
        return jsonify({'id': task_id}), 200
    except sqlite3.OperationalError:
        return jsonify({'error': 'db unavailable'}), 503
    except Exception as e:
        print('update_task error', e)
        return jsonify({'error': 'internal'}), 500

@app.route('/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id: int):
    try:
        service.delete_task(task_id)
        return jsonify({'id': task_id}), 200
    except sqlite3.OperationalError:
        return jsonify({'error': 'db unavailable'}), 503
    except Exception as e:
        print('delete_task error', e)
        return jsonify({'error': 'internal'}), 500

@app.route('/tasks/<int:task_id>/duplicate', methods=['POST'])
def duplicate_task(task_id: int):
    try:
        payload = request.get_json() or {}
        attachments = payload.get('attachments', True)
        schedule = payload.get('schedule', True)
        new_id = service.duplicate_task(task_id, attachments, schedule)
        return jsonify({'id': new_id}), 201
    except ValueError:
        return jsonify({'error': 'not found'}), 404
    except sqlite3.OperationalError:
        return jsonify({'error': 'db unavailable'}), 503
    except Exception as e:
        print('duplicate_task error', e)
        return jsonify({'error': 'internal'}), 500

@app.route('/run_scheduler', methods=['POST'])
def run_scheduler_once():
    try:
        processed = service.run_scheduler_once()
        return jsonify({'processed': processed}), 200
    except Exception as e:
        print('run_scheduler error', e)
        return jsonify({'error': 'internal'}), 500


def run_app(port: int = 5010):
    print('Starting Project B app on port', port)
    app.run(port=port)

if __name__ == '__main__':
    run_app()

