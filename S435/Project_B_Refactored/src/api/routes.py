from flask import Flask, jsonify, request
from src.services import task_service
from src.repositories import task_repo
from src.scheduler import scheduler

app = Flask(__name__)

@app.route('/tasks', methods=['POST'])
def create_task():
    payload = request.json or {}
    if 'title' not in payload:
        return jsonify({'error':'title required'}), 400
    task = task_service.create_task(payload)
    return jsonify(task), 201

@app.route('/tasks/<task_id>', methods=['GET'])
def get_task(task_id):
    t = task_service.get_task(task_id)
    if not t:
        return jsonify({'error':'not found'}), 404
    return jsonify(t), 200

@app.route('/tasks/<task_id>', methods=['PUT'])
def update_task(task_id):
    payload = request.json or {}
    t = task_service.update_task(task_id, payload)
    if not t:
        return jsonify({'error':'not found'}), 404
    return jsonify(t), 200

@app.route('/tasks/<task_id>', methods=['DELETE'])
def delete_task(task_id):
    ok = task_service.delete_task(task_id)
    if not ok:
        return jsonify({'error':'not found'}), 404
    return jsonify({'deleted': True}), 200

@app.route('/tasks/<task_id>/duplicate', methods=['POST'])
def duplicate_task(task_id):
    t = task_service.duplicate_task(task_id)
    if not t:
        return jsonify({'error':'not found'}), 404
    return jsonify(t), 201

@app.route('/debug/notifications', methods=['GET'])
def debug_notifications():
    return jsonify({'notifications': scheduler.get_notifications(), 'scheduled_jobs': scheduler.get_scheduled()}), 200

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status':'ok'}), 200


if __name__ == '__main__':
    task_repo.init_db()
    scheduler.start()
    app.run(port=6001, debug=False)

