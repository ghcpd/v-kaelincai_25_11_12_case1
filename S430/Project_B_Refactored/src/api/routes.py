from flask import Flask, jsonify, request
from ..repositories.task_repo import TaskRepository
from ..scheduler.scheduler import Scheduler
from ..services.task_service import TaskService

app = Flask(__name__)
repo = TaskRepository()
scheduler = Scheduler()
service = TaskService(repo, scheduler)
scheduler.start()

@app.route('/tasks', methods=['POST'])
def create_task():
    payload = request.json or {}
    r = service.create(payload)
    return jsonify(r), r.get('status', 201)

@app.route('/tasks/<task_id>', methods=['GET'])
def get_task(task_id):
    t = service.get(task_id)
    if not t:
        return jsonify({'error': 'not found'}), 404
    return jsonify(t)

@app.route('/tasks/<task_id>', methods=['PUT'])
def update_task(task_id):
    r = service.update(task_id, request.json or {})
    return jsonify(r), r.get('status', 200)

@app.route('/tasks/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    r = service.delete(task_id)
    return '', r.get('status', 204)

@app.route('/tasks/<task_id>/duplicate', methods=['POST'])
def duplicate_task(task_id):
    r = service.duplicate(task_id)
    return jsonify(r), r.get('status', 200)

@app.route('/_consume', methods=['POST'])
def consume_queue():
    q = scheduler.get_queue()
    # We simply return queued items; in a real env they'd be emitted
    return jsonify({'consumed': len(q), 'items': q})

