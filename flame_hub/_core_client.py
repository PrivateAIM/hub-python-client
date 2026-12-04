from enum import Enum
import typing as t
import uuid
from datetime import datetime
import warnings

import httpx2 as httpx
import typing_extensions as te
from pydantic import WrapValidator, Field, BeforeValidator, AliasChoices, model_serializer
from pydantic.alias_generators import to_camel

from flame_hub._auth_client import Realm
from flame_hub._base_client import (
    BaseClient,
    obtain_uuid_from,
    UNSET,
    UNSET_T,
    FindAllKwargs,
    GetKwargs,
    ClientKwargs,
    uuid_validator,
    IsOptionalField,
    IsIncludable,
    build_filter_params,
    ResourceListResult,
    AuthParam,
    BaseKwargs,
    ConfigBaseModel,
    SingleResourceResult,
)
from flame_hub._defaults import DEFAULT_CORE_BASE_URL
from flame_hub._storage_client import Bucket, BucketFile


class CoreBaseModel(ConfigBaseModel):
    pass


RegistryCommand = t.Literal["setup", "cleanup"]


class CreateRegistry(CoreBaseModel):
    name: str
    host: str
    account_name: str | None
    account_secret: t.Annotated[str | None, IsOptionalField] = None


class Registry(CreateRegistry):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class UpdateRegistry(CoreBaseModel):
    name: str | UNSET_T = UNSET
    host: str | UNSET_T = UNSET
    account_name: str | None | UNSET_T = UNSET
    account_secret: str | None | UNSET_T = UNSET


RegistryProjectType = t.Literal["default", "aggregator", "incoming", "outgoing", "masterImages", "node"]


class CreateRegistryProject(CoreBaseModel):
    name: str
    type: RegistryProjectType
    registry_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    external_name: str
    account_name: str | None
    account_secret: t.Annotated[str | None, IsOptionalField] = None


class RegistryProject(CreateRegistryProject):
    id: uuid.UUID
    public: bool
    external_id: str | None
    account_id: str | None
    webhook_name: str | None
    webhook_exists: bool | None
    realm_id: uuid.UUID | None
    registry: t.Annotated[Registry | None, IsIncludable] = None
    created_at: datetime
    updated_at: datetime


class UpdateRegistryProject(CoreBaseModel):
    name: str | UNSET_T = UNSET
    type: RegistryProjectType | UNSET_T = UNSET
    registry_id: t.Annotated[uuid.UUID | UNSET_T, Field(), WrapValidator(uuid_validator)] = UNSET
    external_name: str | UNSET_T = UNSET
    account_name: str | None | UNSET_T = UNSET
    account_secret: str | None | UNSET_T = UNSET


NodeType = t.Literal["aggregator", "default"]


class CreateNode(CoreBaseModel):
    external_name: str | None
    hidden: bool | None
    name: str
    realm_id: t.Annotated[uuid.UUID | None, Field(), WrapValidator(uuid_validator)]
    registry_id: t.Annotated[uuid.UUID | None, Field(), WrapValidator(uuid_validator)]
    type: NodeType | None


class Node(CreateNode):
    id: uuid.UUID
    public_key: str | None
    online: bool
    registry: t.Annotated[Registry | None, IsIncludable] = None
    registry_project_id: uuid.UUID | None
    registry_project: t.Annotated[RegistryProject | None, IsIncludable] = None
    client_id: uuid.UUID | None
    version: str | None
    created_at: datetime
    updated_at: datetime


class UpdateNode(CoreBaseModel):
    hidden: bool | UNSET_T = UNSET
    external_name: str | None | UNSET_T = UNSET
    type: NodeType | UNSET_T = UNSET
    public_key: str | None | UNSET_T = UNSET
    realm_id: t.Annotated[uuid.UUID | UNSET_T, Field(), WrapValidator(uuid_validator)] = UNSET
    registry_id: t.Annotated[uuid.UUID | None | UNSET_T, Field(), WrapValidator(uuid_validator)] = UNSET


class NodeRegistryCredentials(CoreBaseModel):
    host: str
    external_name: str
    account_name: str | None
    account_secret: str | None


NodeComponentStatus = t.Literal["ok", "error", "disabled"]
NodeComponentName = t.Literal["api", "ui", "podOrchestrator", "storage", "messenger", "kong", "idp", "victoriaLogs"]


class NodeComponentReport(CoreBaseModel):
    """Status report of a single node component. Omitted (:any:`None`) counters and ``version`` keep the value stored
    on the Hub, an omitted ``message`` clears it."""

    name: NodeComponentName
    status: NodeComponentStatus
    version: str | None = None
    message: str | None = None
    latency: float | None = None
    uptime: int | None = None
    checks_total: int | None = None
    checks_successful: int | None = None


class NodeComponentsReport(CoreBaseModel):
    """Status snapshot of all components of a node. ``version`` is the node's deployed version."""

    version: str | None = None
    components: list[NodeComponentReport]


class NodeComponent(CoreBaseModel):
    id: uuid.UUID
    node_id: uuid.UUID
    node: t.Annotated[Node | None, IsIncludable] = None
    name: str
    version: str | None
    status: NodeComponentStatus
    message: str | None
    latency: float | None
    uptime: int | None
    checks_total: int | None
    checks_successful: int | None
    reported_at: datetime
    created_at: datetime
    updated_at: datetime


class ClientCredentials(CoreBaseModel):
    id: uuid.UUID
    secret: str | None
    name: str
    display_name: str


class UpdateClientCredentials(CoreBaseModel):
    secret: str | None | UNSET_T = UNSET
    name: str | UNSET_T = UNSET
    display_name: str | UNSET_T = UNSET


class MasterImageGroup(CoreBaseModel):
    id: uuid.UUID
    name: str
    path: str
    virtual_path: str
    created_at: datetime
    updated_at: datetime


class MasterImageCommandArgument(te.TypedDict):
    value: str
    position: t.Literal["before", "after"] | None


def ensure_position_none(value: t.Any) -> t.Any:
    # see https://github.com/PrivateAIM/hub-python-client/issues/42
    # `position` can be absent. if that's the case, validation fails because
    # MasterImageCommandArgument is a TypedDict and cannot supply default values.
    # therefore this validator checks if `position` is absent and, if so, sets it to None.
    if not isinstance(value, list) or not all(isinstance(v_dict, dict) for v_dict in value):
        raise ValueError("value must be a list of dicts")

    for v_idx, v_dict in enumerate(value):
        if "position" not in v_dict:
            value[v_idx]["position"] = None

    return value


ProcessStatus = t.Literal["starting", "started", "stopping", "stopped", "executing", "executed", "failed"]


class MasterImage(CoreBaseModel):
    id: uuid.UUID
    path: str | None
    virtual_path: str
    group_virtual_path: str
    build_status: ProcessStatus | None
    build_progress: int | None
    name: str
    command: str | None
    command_arguments: t.Annotated[list[MasterImageCommandArgument] | None, BeforeValidator(ensure_position_none)]
    created_at: datetime
    updated_at: datetime


class CreateProject(CoreBaseModel):
    description: str | None
    master_image_id: t.Annotated[uuid.UUID | None, Field(), WrapValidator(uuid_validator)]
    name: str
    display_name: str | None


class Project(CreateProject):
    id: uuid.UUID
    analyses: int
    nodes: int
    master_image: t.Annotated[MasterImage | None, IsIncludable] = None
    created_at: datetime
    updated_at: datetime
    realm_id: uuid.UUID
    user_id: uuid.UUID | None


class UpdateProject(CoreBaseModel):
    description: str | None | UNSET_T = UNSET
    master_image_id: t.Annotated[uuid.UUID | None | UNSET_T, Field(), WrapValidator(uuid_validator)] = UNSET
    name: str | UNSET_T = UNSET
    display_name: str | None | UNSET_T = UNSET


ProjectNodeApprovalStatus = t.Literal["rejected", "approved"]


class CreateProjectNode(CoreBaseModel):
    node_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    project_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]


class ProjectNode(CreateProjectNode):
    id: uuid.UUID
    approval_status: ProjectNodeApprovalStatus | None
    comment: str | None
    created_at: datetime
    updated_at: datetime
    node: t.Annotated[Node | None, IsIncludable] = None
    project: t.Annotated[Project | None, IsIncludable] = None
    project_realm_id: uuid.UUID
    node_realm_id: uuid.UUID


class UpdateProjectNode(CoreBaseModel):
    comment: str | None | UNSET_T = UNSET
    approval_status: ProjectNodeApprovalStatus | None | UNSET_T = UNSET


LogLevel = t.Literal["emerg", "alert", "crit", "error", "warn", "notice", "info", "debug"]
LogChannel = t.Literal["http", "websocket", "background", "system"]


class Log(CoreBaseModel):
    time: str
    message: str
    service: str
    channel: LogChannel
    level: LogLevel
    labels: dict[str, str | None]


class CreateAnalysis(CoreBaseModel):
    description: str | None
    name: str | None
    display_name: str | None
    project_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    master_image_id: t.Annotated[uuid.UUID | None, Field(), WrapValidator(uuid_validator)]
    registry_id: t.Annotated[uuid.UUID | None, Field(), WrapValidator(uuid_validator)]
    image_command_arguments: t.Annotated[
        list[MasterImageCommandArgument],
        Field(default_factory=list),
        BeforeValidator(lambda args: [] if args is None else ensure_position_none(args)),
    ]


class Analysis(CreateAnalysis):
    id: uuid.UUID
    nodes: int
    nodes_approved: int
    configuration_locked: bool
    configuration_entrypoint_valid: bool
    configuration_image_valid: bool
    configuration_node_aggregator_valid: bool
    configuration_node_default_valid: bool
    configuration_nodes_valid: bool
    build_status: ProcessStatus | None
    # TODO: Drop build_nodes_valid in favor of distribution_nodes_valid in the next major version.
    distribution_nodes_valid: bool = Field(
        validation_alias=AliasChoices(
            "distribution_nodes_valid",
            "distributionNodesValid",
            "build_nodes_valid",
            "buildNodesValid",
        )
    )
    build_progress: int | None
    build_hash: str | None
    build_os: str | None
    build_size: int | None
    distribution_status: ProcessStatus | None
    distribution_progress: int | None
    execution_status: ProcessStatus | None
    execution_progress: int | None
    created_at: datetime
    updated_at: datetime
    registry: t.Annotated[Registry | None, IsIncludable] = None
    realm_id: uuid.UUID
    user_id: uuid.UUID
    client_id: uuid.UUID | None
    project_id: uuid.UUID
    project: t.Annotated[Project | None, IsIncludable] = None
    master_image: t.Annotated[MasterImage | None, IsIncludable] = None

    @property
    def build_nodes_valid(self) -> bool:
        warnings.warn(
            "'build_nodes_valid' is deprecated, use 'distribution_nodes_valid' instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.distribution_nodes_valid


class UpdateAnalysis(CoreBaseModel):
    description: str | None | UNSET_T = UNSET
    name: str | UNSET_T = UNSET
    display_name: str | None | UNSET_T = UNSET
    master_image_id: t.Annotated[uuid.UUID | None | UNSET_T, Field(), WrapValidator(uuid_validator)] = UNSET
    image_command_arguments: (
        t.Annotated[
            list[MasterImageCommandArgument],
            BeforeValidator(lambda args: ensure_position_none(args)),
        ]
        | UNSET_T
    ) = UNSET


AnalysisCommand = t.Literal[
    "buildStart",
    "buildCheck",
    "configurationLock",
    "configurationUnlock",
    "distributionStart",
    "distributionCheck",
    "storageCheck",
]


class StorageCapabilityToken(CoreBaseModel):
    token: str
    expires_at: datetime


class StorageCapability(CoreBaseModel):
    resource_type: t.Literal["bucket", "bucket_file"]
    resource_id: uuid.UUID | str
    actions: list[t.Literal["read", "write", "delete"]]

    @model_serializer
    def serialize_model(self) -> str:
        return f"{to_camel(self.resource_type)}:{self.resource_id}:{','.join(self.actions)}"


class StorageCapabilityTokenRequest(CoreBaseModel):
    capabilities: list[StorageCapability] = Field(serialization_alias="cap")
    lifetime: int


class CreateAnalysisNode(CoreBaseModel):
    analysis_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    node_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]


AnalysisNodeApprovalStatus = t.Literal["rejected", "approved"]


class AnalysisNode(CreateAnalysisNode):
    id: uuid.UUID
    approval_status: AnalysisNodeApprovalStatus | None
    execution_status: ProcessStatus | None
    execution_progress: int | None
    comment: str | None
    artifact_tag: str | None
    artifact_digest: str | None
    created_at: datetime
    updated_at: datetime
    analysis: t.Annotated[Analysis | None, IsIncludable] = None
    node: t.Annotated[Node | None, IsIncludable] = None
    analysis_realm_id: uuid.UUID
    node_realm_id: uuid.UUID


class UpdateAnalysisNode(CoreBaseModel):
    comment: str | None | UNSET_T = UNSET
    approval_status: AnalysisNodeApprovalStatus | None | UNSET_T = UNSET
    execution_status: ProcessStatus | None | UNSET_T = UNSET
    execution_progress: int | None | UNSET_T = UNSET


class CreateAnalysisNodeLog(CoreBaseModel):
    analysis_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    node_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    code: str | None
    status: str | None
    message: str
    level: LogLevel


class AnalysisBucketType(str, Enum):
    CODE = "CODE"
    RESULT = "RESULT"
    TEMP = "TEMP"


class CreateAnalysisBucket(CoreBaseModel):
    type: AnalysisBucketType
    bucket_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    analysis_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]


class AnalysisBucket(CreateAnalysisBucket):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    analysis: t.Annotated[Analysis, IsIncludable] | None = None
    realm_id: uuid.UUID


class CreateAnalysisBucketFile(CoreBaseModel):
    path: str
    bucket_file_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    bucket_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    analysis_bucket_id: t.Annotated[uuid.UUID, Field(), WrapValidator(uuid_validator)]
    root: bool


class AnalysisBucketFile(CreateAnalysisBucketFile):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    analysis_bucket: t.Annotated[AnalysisBucket | None, IsIncludable] = None
    realm_id: uuid.UUID
    user_id: uuid.UUID | None
    client_id: uuid.UUID | None
    analysis_id: uuid.UUID
    analysis: t.Annotated[Analysis | None, IsIncludable] = None


class UpdateAnalysisBucketFile(CoreBaseModel):
    root: bool | UNSET_T = UNSET


class CoreClient(BaseClient):
    """The client which implements all core endpoints.

    This class passes its arguments through to :py:class:`.BaseClient`. Check the documentation of that class for
    further information. Note that ``base_url`` defaults :py:const:`~flame_hub._defaults.DEFAULT_CORE_BASE_URL`.

    See Also
    --------
    :py:class:`.BaseClient`
    """

    def __init__(
        self,
        base_url: str = DEFAULT_CORE_BASE_URL,
        auth: AuthParam = None,
        **kwargs: te.Unpack[ClientKwargs],
    ):
        super().__init__(base_url, auth, **kwargs)

    def get_nodes(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[Node]:
        return self._get_all_resources(Node, "nodes", **params)

    def find_nodes(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Node]:
        return self._find_all_resources(Node, "nodes", **params)

    def create_node(
        self,
        name: str,
        realm_id: Realm | str | uuid.UUID | None = None,
        registry_id: Registry | uuid.UUID | str | None = None,
        external_name: str | None = None,
        node_type: NodeType = "default",
        hidden: bool = False,
        **params: te.Unpack[BaseKwargs],
    ) -> Node:
        return self._create_resource(
            Node,
            CreateNode(
                name=name,
                realm_id=realm_id,
                external_name=external_name,
                hidden=hidden,
                registry_id=registry_id,
                type=node_type,
            ),
            "nodes",
            **params,
        )

    def get_node(self, node_id: Node | uuid.UUID | str, **params: te.Unpack[GetKwargs]) -> SingleResourceResult[Node]:
        return self._get_single_resource(Node, "nodes", node_id, **params)

    def delete_node(
        self,
        node_id: Node | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._delete_resource("nodes", node_id, **params)

    def update_node(
        self,
        node_id: Node | uuid.UUID | str,
        external_name: str | None | UNSET_T = UNSET,
        hidden: bool | UNSET_T = UNSET,
        node_type: NodeType | UNSET_T = UNSET,
        realm_id: Realm | str | uuid.UUID | UNSET_T = UNSET,
        registry_id: Registry | str | uuid.UUID | None | UNSET_T = UNSET,
        public_key: str | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> Node:
        return self._update_resource(
            Node,
            UpdateNode(
                external_name=external_name,
                hidden=hidden,
                type=node_type,
                public_key=public_key,
                realm_id=realm_id,
                registry_id=registry_id,
            ),
            "nodes",
            node_id,
            **params,
        )

    def get_node_registry_credentials(
        self,
        node_id: Node | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[NodeRegistryCredentials]:
        """Returns the node's registry project credentials."""

        return self._get_single_resource(
            NodeRegistryCredentials,
            "nodes",
            node_id,
            "registry",
            "credentials",
            **params,
        )

    def get_node_client_credentials(
        self,
        node_id: Node | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[ClientCredentials]:
        """Returns the node's client credentials."""

        return self._get_single_resource(
            ClientCredentials,
            "nodes",
            node_id,
            "client",
            "credentials",
            **params,
        )

    def update_node_client_credentials(
        self,
        node_id: Node | uuid.UUID | str,
        secret: str | None | UNSET_T = UNSET,
        name: str | UNSET_T = UNSET,
        display_name: str | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> ClientCredentials:
        """Update the node's client credentials. If ``secret`` is set to :any:`None`, then the Hub will create and set
        a random secret."""

        return self._update_resource(
            ClientCredentials,
            UpdateClientCredentials(
                secret=secret,
                name=name,
                display_name=display_name,
            ),
            "nodes",
            node_id,
            "client",
            "credentials",
            expected_code=httpx.codes.OK.value,
            **params,
        )

    def report_node_status(
        self,
        node_id: Node | uuid.UUID | str,
        components: list[NodeComponentReport],
        version: str | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> list[NodeComponent]:
        """Report a status snapshot of all components of a node. The snapshot replaces the node's component set, so
        components missing from ``components`` are removed. ``version`` sets the node's deployed version. Only the
        node's own client is allowed to report."""

        r = self._request(
            "PUT",
            "nodes",
            node_id,
            "status",
            expected_code=httpx.codes.OK.value,
            json=NodeComponentsReport(version=version, components=components).model_dump(
                mode="json", exclude_none=True
            ),
            **params,
        )

        return [NodeComponent(**component) for component in r.json()["data"]]

    def report_node_component_status(
        self,
        node_id: Node | uuid.UUID | str,
        name: NodeComponentName,
        status: NodeComponentStatus,
        version: str | None = None,
        message: str | None = None,
        latency: float | None = None,
        uptime: int | None = None,
        checks_total: int | None = None,
        checks_successful: int | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> NodeComponent:
        """Report the status of a single node component without touching the node's other components. Only the
        node's own client is allowed to report."""

        report = NodeComponentReport(
            name=name,
            status=status,
            version=version,
            message=message,
            latency=latency,
            uptime=uptime,
            checks_total=checks_total,
            checks_successful=checks_successful,
        )
        r = self._request(
            "PUT",
            "nodes",
            node_id,
            "components",
            name,
            "status",
            expected_code=httpx.codes.OK.value,
            # The component name is taken from the path.
            json=report.model_dump(mode="json", exclude_none=True, exclude={"name"}),
            **params,
        )

        return NodeComponent(**r.json()["data"])

    def get_node_components(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[NodeComponent]:
        return self._get_all_resources(NodeComponent, "node-components", **params)

    def find_node_components(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[NodeComponent]:
        return self._find_all_resources(NodeComponent, "node-components", **params)

    def get_master_image_groups(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[MasterImageGroup]:
        return self._get_all_resources(MasterImageGroup, "master-image-groups", **params)

    def get_master_image_group(
        self, master_image_group_id: MasterImageGroup | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[MasterImageGroup]:
        return self._get_single_resource(MasterImageGroup, "master-image-groups", master_image_group_id, **params)

    def find_master_image_groups(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[MasterImageGroup]:
        return self._find_all_resources(MasterImageGroup, "master-image-groups", **params)

    def get_master_images(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[MasterImage]:
        return self._get_all_resources(MasterImage, "master-images", **params)

    def get_master_image(
        self, master_image_id: MasterImage | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[MasterImage]:
        return self._get_single_resource(MasterImage, "master-images", master_image_id, **params)

    def find_master_images(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[MasterImage]:
        return self._find_all_resources(MasterImage, "master-images", **params)

    def get_projects(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[Project]:
        return self._get_all_resources(Project, "projects", **params)

    def find_projects(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Project]:
        return self._find_all_resources(Project, "projects", **params)

    def sync_master_images(self, **params: te.Unpack[BaseKwargs]):
        """This method will start to synchronize the master images. Note that an error is raised if you request a
        synchronization while the Hub instance is still synchronizing master images.
        """

        self._request(
            "POST",
            "master-images",
            "command",
            expected_code=httpx.codes.ACCEPTED.value,
            json={"command": "sync"},
            **params,
        )

    def build_master_image(self, master_image_id: MasterImage | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        """This method will command the Hub to start building a master image. Note that building a master image could
        take some time.
        """

        self._request(
            "POST",
            "master-images",
            "command",
            expected_code=httpx.codes.ACCEPTED.value,
            json={"command": "build", "id": str(obtain_uuid_from(master_image_id))},
            **params,
        )

    def create_project(
        self,
        name: str,
        display_name: str | None = None,
        master_image_id: MasterImage | uuid.UUID | str | None = None,
        description: str | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> Project:
        return self._create_resource(
            Project,
            CreateProject(
                name=name,
                master_image_id=master_image_id,
                description=description,
                display_name=display_name,
            ),
            "projects",
            **params,
        )

    def delete_project(self, project_id: Project | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        self._delete_resource("projects", project_id, **params)

    def get_project(
        self,
        project_id: Project | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[Project]:
        return self._get_single_resource(Project, "projects", project_id, **params)

    def update_project(
        self,
        project_id: Project | uuid.UUID | str,
        description: str | None | UNSET_T = UNSET,
        master_image_id: MasterImage | str | uuid.UUID | None | UNSET_T = UNSET,
        name: str | UNSET_T = UNSET,
        display_name: str | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> Project:
        return self._update_resource(
            Project,
            UpdateProject(
                description=description, master_image_id=master_image_id, name=name, display_name=display_name
            ),
            "projects",
            project_id,
            **params,
        )

    def create_project_node(
        self, project_id: Project | uuid.UUID | str, node_id: Node | uuid.UUID | str, **params: te.Unpack[BaseKwargs]
    ) -> ProjectNode:
        return self._create_resource(
            ProjectNode,
            CreateProjectNode(project_id=project_id, node_id=node_id),
            "project-nodes",
            **params,
        )

    def delete_project_node(self, project_node_id: ProjectNode | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        self._delete_resource("project-nodes", project_node_id, **params)

    def get_project_nodes(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[ProjectNode]:
        return self._get_all_resources(ProjectNode, "project-nodes", **params)

    def find_project_nodes(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[ProjectNode]:
        return self._find_all_resources(ProjectNode, "project-nodes", **params)

    def get_project_node(
        self, project_node_id: ProjectNode | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[ProjectNode]:
        return self._get_single_resource(ProjectNode, "project-nodes", project_node_id, **params)

    def update_project_node(
        self,
        project_node_id: ProjectNode | uuid.UUID | str,
        comment: str | None | UNSET_T = UNSET,
        approval_status: ProjectNodeApprovalStatus | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ):
        return self._update_resource(
            ProjectNode,
            UpdateProjectNode(comment=comment, approval_status=approval_status),
            "project-nodes",
            project_node_id,
            **params,
        )

    def create_analysis(
        self,
        project_id: Project | uuid.UUID | str,
        name: str | None = None,
        display_name: str | None = None,
        description: str | None = None,
        master_image_id: MasterImage | uuid.UUID | str | None = None,
        registry_id: Registry | uuid.UUID | str | None = None,
        image_command_arguments: list[MasterImageCommandArgument] | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> Analysis:
        return self._create_resource(
            Analysis,
            CreateAnalysis(
                project_id=project_id,
                name=name,
                display_name=display_name,
                description=description,
                master_image_id=master_image_id,
                registry_id=registry_id,
                image_command_arguments=image_command_arguments,
            ),
            "analyses",
            **params,
        )

    def delete_analysis(self, analysis_id: Analysis | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        self._delete_resource("analyses", analysis_id, **params)

    def get_analyses(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[Analysis]:
        return self._get_all_resources(Analysis, "analyses", **params)

    def find_analyses(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Analysis]:
        return self._find_all_resources(Analysis, "analyses", **params)

    def get_analysis(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[Analysis]:
        return self._get_single_resource(Analysis, "analyses", analysis_id, **params)

    def update_analysis(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        name: str | None | UNSET_T = UNSET,
        display_name: str | None | UNSET_T = UNSET,
        description: str | None | UNSET_T = UNSET,
        master_image_id: MasterImage | uuid.UUID | str | None | UNSET_T = UNSET,
        image_command_arguments: list[MasterImageCommandArgument] | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> Analysis:
        return self._update_resource(
            Analysis,
            UpdateAnalysis(
                name=name,
                display_name=display_name,
                description=description,
                master_image_id=master_image_id,
                image_command_arguments=image_command_arguments,
            ),
            "analyses",
            analysis_id,
            **params,
        )

    def send_analysis_command(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        command: AnalysisCommand,
        **params: te.Unpack[BaseKwargs],
    ) -> Analysis:
        r = self._request(
            "POST",
            "analyses",
            obtain_uuid_from(analysis_id),
            "command",
            expected_code=httpx.codes.ACCEPTED.value,
            json={"command": command},
            **params,
        )

        return Analysis(**r.json()["data"])

    def get_analysis_client_credentials(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[ClientCredentials]:
        """Returns the client credentials of the analysis."""

        return self._get_single_resource(
            ClientCredentials,
            "analyses",
            analysis_id,
            "client",
            "credentials",
            **params,
        )

    def update_analysis_client_credentials(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        secret: str | None | UNSET_T = UNSET,
        name: str | UNSET_T = UNSET,
        display_name: str | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> ClientCredentials:
        """Update the client credentials of the analysis. If ``secret`` is set to :any:`None`, then the Hub will create
        and set a random secret."""

        return self._update_resource(
            ClientCredentials,
            UpdateClientCredentials(
                secret=secret,
                name=name,
                display_name=display_name,
            ),
            "analyses",
            analysis_id,
            "client",
            "credentials",
            expected_code=httpx.codes.OK.value,
            **params,
        )

    def mint_storage_cap_token(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        capability_request: StorageCapabilityTokenRequest,
        **params: te.Unpack[BaseKwargs],
    ) -> StorageCapabilityToken:
        return self._create_resource(
            StorageCapabilityToken,
            capability_request,
            "analyses",
            analysis_id,
            "storage",
            "token",
            expected_code=httpx.codes.OK.value,
            **params,
        )

    def create_analysis_node(
        self, analysis_id: Analysis | uuid.UUID | str, node_id: Node | uuid.UUID | str, **params: te.Unpack[BaseKwargs]
    ) -> AnalysisNode:
        return self._create_resource(
            AnalysisNode,
            CreateAnalysisNode(analysis_id=analysis_id, node_id=node_id),
            "analysis-nodes",
            **params,
        )

    def delete_analysis_node(self, analysis_node_id: AnalysisNode | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        self._delete_resource("analysis-nodes", analysis_node_id, **params)

    def update_analysis_node(
        self,
        analysis_node_id: AnalysisNode | uuid.UUID | str,
        comment: str | None | UNSET_T = UNSET,
        approval_status: AnalysisNodeApprovalStatus | None | UNSET_T = UNSET,
        execution_status: ProcessStatus | None | UNSET_T = UNSET,
        execution_progress: int | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> AnalysisNode:
        return self._update_resource(
            AnalysisNode,
            UpdateAnalysisNode(
                comment=comment,
                approval_status=approval_status,
                execution_status=execution_status,
                execution_progress=execution_progress,
            ),
            "analysis-nodes",
            analysis_node_id,
            **params,
        )

    def get_analysis_node(
        self, analysis_node_id: AnalysisNode | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[AnalysisNode]:
        return self._get_single_resource(AnalysisNode, "analysis-nodes", analysis_node_id, **params)

    def get_analysis_nodes(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[AnalysisNode]:
        return self._get_all_resources(AnalysisNode, "analysis-nodes", **params)

    def find_analysis_nodes(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[AnalysisNode]:
        return self._find_all_resources(AnalysisNode, "analysis-nodes", **params)

    def create_analysis_node_log(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        node_id: Node | uuid.UUID | str,
        level: LogLevel,
        message: str,
        status: str | None = None,
        code: str | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> Log:
        return self._create_resource(
            Log,
            CreateAnalysisNodeLog(
                analysis_id=analysis_id,
                node_id=node_id,
                level=level,
                message=message,
                status=status,
                code=code,
            ),
            "analysis-node-logs",
            expected_code=httpx.codes.ACCEPTED.value,
            **params,
        )

    def delete_analysis_node_logs(
        self,
        analysis_id: Analysis | uuid.UUID | str,
        node_id: Node | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._request(
            "DELETE",
            "analysis-node-logs",
            expected_code=httpx.codes.ACCEPTED.value,
            params=build_filter_params(
                {
                    "analysis_id": str(obtain_uuid_from(analysis_id)),
                    "node_id": str(obtain_uuid_from(node_id)),
                }
            ),
            **params,
        )

    def find_analysis_node_logs(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Log]:
        return self._find_all_resources(Log, "analysis-node-logs", **params)

    def create_analysis_bucket(
        self,
        bucket_type: AnalysisBucketType,
        bucket_id: Bucket | uuid.UUID | str,
        analysis_id: Analysis | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ) -> AnalysisBucket:
        return self._create_resource(
            AnalysisBucket,
            CreateAnalysisBucket(
                type=bucket_type,
                bucket_id=bucket_id,
                analysis_id=analysis_id,
            ),
            "analysis-buckets",
            **params,
        )

    def delete_analysis_bucket(
        self,
        analysis_bucket_id: AnalysisBucket | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._delete_resource("analysis-buckets", analysis_bucket_id, **params)

    def get_analysis_buckets(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[AnalysisBucket]:
        return self._get_all_resources(AnalysisBucket, "analysis-buckets", **params)

    def find_analysis_buckets(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[AnalysisBucket]:
        return self._find_all_resources(AnalysisBucket, "analysis-buckets", **params)

    def get_analysis_bucket(
        self, analysis_bucket_id: AnalysisBucket | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[AnalysisBucket]:
        return self._get_single_resource(
            AnalysisBucket,
            "analysis-buckets",
            analysis_bucket_id,
            **params,
        )

    def get_analysis_bucket_files(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[AnalysisBucketFile]:
        return self._get_all_resources(AnalysisBucketFile, "analysis-bucket-files", **params)

    def find_analysis_bucket_files(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[AnalysisBucketFile]:
        return self._find_all_resources(AnalysisBucketFile, "analysis-bucket-files", **params)

    def get_analysis_bucket_file(
        self, analysis_bucket_file_id: AnalysisBucketFile | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[AnalysisBucketFile]:
        return self._get_single_resource(
            AnalysisBucketFile,
            "analysis-bucket-files",
            analysis_bucket_file_id,
            **params,
        )

    def delete_analysis_bucket_file(
        self,
        analysis_bucket_file_id: AnalysisBucketFile | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._delete_resource("analysis-bucket-files", analysis_bucket_file_id, **params)

    def create_analysis_bucket_file(
        self,
        path: str,
        bucket_file_id: BucketFile | uuid.UUID | str,
        bucket_id: Bucket | uuid.UUID | str,
        analysis_bucket_id: AnalysisBucket | uuid.UUID | str,
        is_entrypoint: bool = False,
        **params: te.Unpack[BaseKwargs],
    ) -> AnalysisBucketFile:
        return self._create_resource(
            AnalysisBucketFile,
            CreateAnalysisBucketFile(
                bucket_file_id=bucket_file_id,
                bucket_id=bucket_id,
                analysis_bucket_id=analysis_bucket_id,
                path=path,
                root=is_entrypoint,
            ),
            "analysis-bucket-files",
            **params,
        )

    def update_analysis_bucket_file(
        self,
        analysis_bucket_file_id: AnalysisBucketFile | uuid.UUID | str,
        is_entrypoint: bool | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> AnalysisBucketFile:
        return self._update_resource(
            AnalysisBucketFile,
            UpdateAnalysisBucketFile(root=is_entrypoint),
            "analysis-bucket-files",
            analysis_bucket_file_id,
            **params,
        )

    def create_registry(
        self,
        name: str,
        host: str,
        account_name: str | None = None,
        account_secret: str | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> Registry:
        return self._create_resource(
            Registry,
            CreateRegistry(name=name, host=host, account_name=account_name, account_secret=account_secret),
            "registries",
            **params,
        )

    def get_registry(
        self,
        registry_id: Registry | uuid.UUID | str,
        **params: te.Unpack[GetKwargs],
    ) -> SingleResourceResult[Registry]:
        return self._get_single_resource(Registry, "registries", registry_id, **params)

    def delete_registry(
        self,
        registry_id: Registry | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._delete_resource("registries", registry_id, **params)

    def update_registry(
        self,
        registry_id: Registry | uuid.UUID | str,
        name: str | UNSET_T = UNSET,
        host: str | UNSET_T = UNSET,
        account_name: str | None | UNSET_T = UNSET,
        account_secret: str | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> Registry:
        return self._update_resource(
            Registry,
            UpdateRegistry(name=name, host=host, account_name=account_name, account_secret=account_secret),
            "registries",
            registry_id,
            **params,
        )

    def get_registries(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[Registry]:
        return self._get_all_resources(Registry, "registries", **params)

    def find_registries(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Registry]:
        return self._find_all_resources(Registry, "registries", **params)

    def send_registry_command(
        self,
        registry_id: Registry | uuid.UUID | str,
        command: RegistryCommand,
        **params: te.Unpack[BaseKwargs],
    ):
        self._request(
            "POST",
            "services",
            "registry",
            "command",
            expected_code=httpx.codes.ACCEPTED.value,
            json={"command": command, "id": str(obtain_uuid_from(registry_id))},
            **params,
        )

    def create_registry_project(
        self,
        name: str,
        registry_project_type: RegistryProjectType,
        registry_id: Registry | uuid.UUID | str,
        external_name: str,
        account_name: str | None = None,
        account_secret: str | None = None,
        **params: te.Unpack[BaseKwargs],
    ) -> RegistryProject:
        return self._create_resource(
            RegistryProject,
            CreateRegistryProject(
                name=name,
                type=registry_project_type,
                registry_id=registry_id,
                external_name=external_name,
                account_name=account_name,
                account_secret=account_secret,
            ),
            "registry-projects",
            **params,
        )

    def get_registry_project(
        self, registry_project_id: RegistryProject | uuid.UUID | str, **params: te.Unpack[GetKwargs]
    ) -> SingleResourceResult[RegistryProject]:
        return self._get_single_resource(
            RegistryProject,
            "registry-projects",
            registry_project_id,
            **params,
        )

    def delete_registry_project(
        self,
        registry_project_id: RegistryProject | uuid.UUID | str,
        **params: te.Unpack[BaseKwargs],
    ):
        self._delete_resource("registry-projects", registry_project_id, **params)

    def update_registry_project(
        self,
        registry_project_id: RegistryProject | uuid.UUID | str,
        name: str | UNSET_T = UNSET,
        registry_project_type: RegistryProjectType | UNSET_T = UNSET,
        registry_id: Registry | uuid.UUID | str | UNSET_T = UNSET,
        external_name: str | UNSET_T = UNSET,
        account_name: str | None | UNSET_T = UNSET,
        account_secret: str | None | UNSET_T = UNSET,
        **params: te.Unpack[BaseKwargs],
    ) -> RegistryProject:
        return self._update_resource(
            RegistryProject,
            UpdateRegistryProject(
                name=name,
                type=registry_project_type,
                registry_id=registry_id,
                external_name=external_name,
                account_name=account_name,
                account_secret=account_secret,
            ),
            "registry-projects",
            registry_project_id,
            **params,
        )

    def get_registry_projects(self, **params: te.Unpack[GetKwargs]) -> ResourceListResult[RegistryProject]:
        return self._get_all_resources(
            RegistryProject,
            "registry-projects",
            **params,
        )

    def find_registry_projects(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[RegistryProject]:
        return self._find_all_resources(
            RegistryProject,
            "registry-projects",
            **params,
        )

    def delete_analysis_logs(self, analysis_id: Analysis | uuid.UUID | str, **params: te.Unpack[BaseKwargs]):
        self._request(
            "DELETE",
            "analysis-logs",
            expected_code=httpx.codes.ACCEPTED.value,
            params=build_filter_params({"analysis_id": str(obtain_uuid_from(analysis_id))}),
            **params,
        )

    def find_analysis_logs(self, **params: te.Unpack[FindAllKwargs]) -> ResourceListResult[Log]:
        return self._find_all_resources(Log, "analysis-logs", **params)
