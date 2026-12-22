# * ==============================================================================
# *                          Router: Connections
# * ==============================================================================

from fastapi import APIRouter, HTTPException

from app.dependencies import (
    ConnectionRepositoryDep,
    CurrentUserDep,
    UserRepositoryDep,
)
from app.schemas import ConnectionRequestBody
from domain.models.user import ConnectionSummary, TeacherStudentConnection
from infrastructure.repositories.sql_user_repository import InvalidConnectionError

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("", response_model=list[ConnectionSummary])
def list_connections(
    current_user: CurrentUserDep,
    connection_repository: ConnectionRepositoryDep,
) -> list[ConnectionSummary]:
    return connection_repository.list_for_user(current_user)


@router.post("/request", response_model=TeacherStudentConnection, status_code=201)
def send_connection_request(
    request: ConnectionRequestBody,
    current_user: CurrentUserDep,
    user_repository: UserRepositoryDep,
    connection_repository: ConnectionRepositoryDep,
) -> TeacherStudentConnection:
    target = user_repository.get_by_identifier(request.identifier)
    if not target:
        raise HTTPException(
            status_code=404,
            detail="کاربری با این یوزرنیم (@...) یا کد یکتا یافت نشد.",
        )
    try:
        return connection_repository.request_connection(current_user, target)
    except InvalidConnectionError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/{connection_id}/accept", response_model=TeacherStudentConnection)
def accept_connection(
    connection_id: str,
    current_user: CurrentUserDep,
    connection_repository: ConnectionRepositoryDep,
) -> TeacherStudentConnection:
    try:
        return connection_repository.respond(
            connection_id, acting_user_id=current_user.id, accept=True
        )
    except InvalidConnectionError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/{connection_id}/reject", response_model=TeacherStudentConnection)
def reject_connection(
    connection_id: str,
    current_user: CurrentUserDep,
    connection_repository: ConnectionRepositoryDep,
) -> TeacherStudentConnection:
    try:
        return connection_repository.respond(
            connection_id, acting_user_id=current_user.id, accept=False
        )
    except InvalidConnectionError as error:
        raise HTTPException(status_code=400, detail=str(error))
