from app.core.exceptions import NotFoundError
from app.models.project import Project
from app.models.user import User
from app.repositories.project import ProjectRepository
from app.repositories.user import UserRepository
from app.schemas.common import Page, PageParams
from app.schemas.project import ProjectCreate, ProjectFilter, ProjectRead, ProjectUpdate
from app.services.access import AccessPolicy
from app.services.storage import FileStorage


class ProjectService:
    def __init__(
        self,
        projects: ProjectRepository,
        users: UserRepository,
        access: AccessPolicy,
        storage: FileStorage,
    ) -> None:
        self.projects = projects
        self.users = users
        self.access = access
        self.storage = storage

    async def _get(self, project_id: int, *, with_members: bool = False) -> Project:
        if with_members:
            project = await self.projects.get_with_members(project_id)
        else:
            project = await self.projects.get(project_id)
        if project is None:
            raise NotFoundError(f"Project {project_id} not found")
        return project

    async def get_project(self, user: User, project_id: int) -> Project:
        project = await self._get(project_id)
        await self.access.ensure_can_view_project(user, project)
        return project

    async def list_projects(
        self, user: User, params: PageParams, filters: ProjectFilter
    ) -> Page[ProjectRead]:
        items, total = await self.projects.list_page(
            params, filters, visible_to=self.access.visibility_scope(user)
        )
        return Page.create(items, total, params)

    async def create_project(self, user: User, data: ProjectCreate) -> Project:
        project = await self.projects.add(Project(**data.model_dump(), owner_id=user.id))
        await self.projects.commit()
        await self.projects.refresh(project)
        return project

    async def update_project(self, user: User, project_id: int, data: ProjectUpdate) -> Project:
        project = await self._get(project_id)
        self.access.ensure_can_edit_project(user, project)
        for field, value in data.model_dump().items():
            setattr(project, field, value)
        await self.projects.commit()
        await self.projects.refresh(project)
        return project

    async def delete_project(self, user: User, project_id: int) -> None:
        project = await self._get(project_id)
        self.access.ensure_can_edit_project(user, project)
        files = await self.projects.attachment_files(project_id)
        await self.projects.delete(project)
        await self.projects.commit()
        for stored_name in files:
            self.storage.delete(stored_name)

    # --- участники ---------------------------------------------------------

    async def list_members(self, user: User, project_id: int) -> list[User]:
        project = await self._get(project_id, with_members=True)
        await self.access.ensure_can_view_project(user, project)
        return project.members

    async def add_member(self, user: User, project_id: int, member_id: int) -> list[User]:
        project = await self._get(project_id, with_members=True)
        self.access.ensure_can_edit_project(user, project)
        member = await self.users.get(member_id)
        if member is None:
            raise NotFoundError(f"User {member_id} not found")
        if member.id != project.owner_id and member not in project.members:
            project.members.append(member)
            await self.projects.commit()
        return project.members

    async def remove_member(self, user: User, project_id: int, member_id: int) -> None:
        project = await self._get(project_id, with_members=True)
        self.access.ensure_can_edit_project(user, project)
        member = next((m for m in project.members if m.id == member_id), None)
        if member is None:
            raise NotFoundError("User is not a project member")
        project.members.remove(member)
        await self.projects.commit()
