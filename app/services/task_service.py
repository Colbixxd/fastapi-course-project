from app.schemas.task import TaskCreate, TaskRead, TaskUpdate


class TaskService:
    """Хранилище задач в памяти процесса (данные теряются при перезапуске)."""

    def __init__(self) -> None:
        self._tasks: dict[int, TaskRead] = {}
        self._next_id = 1

    def list_tasks(self) -> list[TaskRead]:
        return list(self._tasks.values())

    def get_task(self, task_id: int) -> TaskRead | None:
        return self._tasks.get(task_id)

    def create_task(self, data: TaskCreate) -> TaskRead:
        task = TaskRead(id=self._next_id, **data.model_dump())
        self._tasks[task.id] = task
        self._next_id += 1
        return task

    def update_task(self, task_id: int, data: TaskUpdate) -> TaskRead | None:
        if task_id not in self._tasks:
            return None
        task = TaskRead(id=task_id, **data.model_dump())
        self._tasks[task_id] = task
        return task

    def delete_task(self, task_id: int) -> bool:
        return self._tasks.pop(task_id, None) is not None


_task_service = TaskService()


def get_task_service() -> TaskService:
    return _task_service
