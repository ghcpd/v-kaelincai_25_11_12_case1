from src.scheduler import scheduler
from datetime import datetime, timedelta
import time


def test_schedule_and_notification():
    scheduler.start()
    # clear any existing
    for j in list(scheduler.get_scheduled()):
        scheduler.remove_jobs_for_task(j['task_id'])
    # schedule a job in 1 second
    when = datetime.utcnow() + timedelta(seconds=1)
    scheduler.schedule_notification('t1', when)
    time.sleep(2)
    notifications = scheduler.get_notifications()
    assert any(n['task_id']=='t1' for n in notifications)

    # cleanup
    scheduler.stop()
