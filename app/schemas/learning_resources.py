from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LearningCategoryResponse(BaseModel):
    id: int
    name: str
    slug: str
    sort_order: int = 0
    resource_count: int = 0


class LearningResourceResponse(BaseModel):
    id: int
    display_title: str
    category: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)
    share_url: str
    platform: str
    latest_source_at: datetime | None = None
    updated_at: datetime | None = None
    created_at: datetime | None = None


class LearningResourceListResponse(BaseModel):
    items: list[LearningResourceResponse]
    total: int
    page: int = 1
    page_size: int = 50


class LearningChannelAdminResponse(BaseModel):
    channel_id: int
    channel_key: str
    channel_title: str
    config_id: int | None = None
    is_enabled: bool = False
    target_account_id: int | None = None
    save_root: str = ""
    backfill_policy: str = "new_messages_only"
    last_processed_message_id: int | None = None
    last_error_message: str | None = None


class LearningAccountAdminResponse(BaseModel):
    id: int
    platform: str
    account_name: str
    default_save_root: str
    is_enabled: bool


class LearningCategoryAdminResponse(BaseModel):
    id: int
    name: str
    slug: str
    directory_name: str
    is_enabled: bool
    show_in_tabs: bool
    sort_order: int
    resource_count: int = 0


class LearningAdminOverviewResponse(BaseModel):
    channels: list[LearningChannelAdminResponse]
    accounts: list[LearningAccountAdminResponse]
    categories: list[LearningCategoryAdminResponse]


class LearningChannelUpdateRequest(BaseModel):
    is_enabled: bool | None = None
    target_account_id: int | None = Field(default=None, ge=1)
    save_root: str | None = Field(default=None, max_length=255)
    channel_title: str | None = Field(default=None, max_length=255)


class LearningChannelUpdateResponse(BaseModel):
    channel_id: int
    channel_key: str
    config_id: int
    is_enabled: bool
    target_account_id: int | None = None
    save_root: str = ""


class LearningResourceAdminResponse(BaseModel):
    id: int
    display_title: str
    status: str
    category: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)
    share_url: str | None = None
    platform: str = ""
    source_channel_key: str = ""
    latest_source_at: datetime | None = None
    updated_at: datetime | None = None
    created_at: datetime | None = None
    remote_cleanup_available: bool = False


class LearningResourceAdminListResponse(BaseModel):
    items: list[LearningResourceAdminResponse]
    total: int
    page: int = 1
    page_size: int = 50


class LearningResourceVisibilityRequest(BaseModel):
    visible: bool


class LearningResourceUpdateRequest(BaseModel):
    display_title: str = Field(min_length=1, max_length=255)
    category: str = Field(default="待分类", max_length=120)
    tags: list[str] = Field(default_factory=list)
    share_url: str = Field(default="", max_length=2048)


class LearningResourceDeleteResponse(BaseModel):
    deleted_resources: int = 0
    deleted_links: int = 0
    deleted_transfer_jobs: int = 0
    deleted_import_jobs: int = 0
    deleted_batches: int = 0
    deleted_categories: int = 0
    remote_delete_requested: bool = False
    remote_deleted: int = 0
    remote_already_missing: int = 0
    remote_recycle_bin_cleared: int = 0


class LearningDuplicateItemResponse(BaseModel):
    id: int
    display_title: str
    status: str
    category: dict[str, Any] | None = None
    tags: list[str] = Field(default_factory=list)
    share_url: str | None = None
    platform: str = ""
    source_channel_key: str = ""
    latest_source_at: datetime | None = None
    updated_at: datetime | None = None
    created_at: datetime | None = None
    remote_cleanup_available: bool = False
    is_latest: bool = False


class LearningDuplicateGroupResponse(BaseModel):
    normalized_title: str
    title: str
    keep_resource_id: int
    items: list[LearningDuplicateItemResponse] = Field(default_factory=list)


class LearningDuplicateListResponse(BaseModel):
    groups: list[LearningDuplicateGroupResponse] = Field(default_factory=list)
    group_count: int = 0
    duplicate_count: int = 0


class LearningDuplicateCleanupRequest(BaseModel):
    delete_remote_resources: bool = False


class LearningDuplicateCleanupResponse(BaseModel):
    groups_processed: int = 0
    deleted_resources: int = 0
    skipped_resources: int = 0
    remote_delete_requested: bool = False
    remote_deleted: int = 0
    remote_already_missing: int = 0
    remote_recycle_bin_cleared: int = 0
    failures: list[dict[str, Any]] = Field(default_factory=list)


class LearningInvalidCleanupTaskResponse(BaseModel):
    task_id: str
    status: str
    progress: int = 0
    current_phase: str = "queued"
    total_resources: int = 0
    total_links: int = 0
    checked_links: int = 0
    valid_links: int = 0
    invalid_links: int = 0
    uncertain_links: int = 0
    failed_records: int = 0
    deleted_resources: int = 0
    skipped_resources: int = 0
    deletion_total: int = 0
    deletion_checked: int = 0
    failures: list[dict[str, Any]] = Field(default_factory=list)
    failure_count: int = 0
    error: str | None = None
    started_at: str | None = None
    updated_at: str | None = None
    completed_at: str | None = None
    reused_existing: bool = False


class LearningDirectoryResponse(BaseModel):
    id: str
    name: str
    is_dir: bool = True


class LearningDirectoryListResponse(BaseModel):
    account_id: int
    parent_id: str
    items: list[LearningDirectoryResponse]


class LearningImportPreviewResponse(BaseModel):
    id: int
    filename: str
    status: str
    records: list[dict[str, Any]] = Field(default_factory=list)
    invalid_rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    valid_count: int = 0
    total_records: int = 0
    total_links: int = 0
    duplicate_count: int = 0
    invalid_count: int = 0


class LearningImportConfirmRequest(BaseModel):
    mode: str = Field(default="direct", min_length=1, max_length=32)
    target_account_id: int | None = Field(default=None, ge=1)
    save_root: str | None = Field(default=None, max_length=255)


class LearningImportConfirmResponse(BaseModel):
    job_id: int
    status: str
    mode: str
    created_count: int = 0
    link_count: int = 0
    queued_count: int = 0
    batch_id: int | None = None


class LearningAutomationTaskChannelRequest(BaseModel):
    id: int | None = Field(default=None, ge=1)
    channel_id: int = Field(ge=1)
    is_enabled: bool = True
    default_category_id: int | None = Field(default=None, ge=1)


class LearningAutomationTaskTargetRequest(BaseModel):
    id: int | None = Field(default=None, ge=1)
    target_account_id: int = Field(ge=1)
    save_root_id: str = Field(default="0", max_length=255)
    save_root_name: str = Field(default="", max_length=255)
    auto_create_category_dirs: bool = True
    is_enabled: bool = True


class LearningAutomationTaskCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    is_enabled: bool = False
    backfill_policy: str = Field(default="new_messages_only", max_length=32)
    channels: list[LearningAutomationTaskChannelRequest] = Field(min_length=1)
    targets: list[LearningAutomationTaskTargetRequest] = Field(min_length=1)


class LearningAutomationTaskUpdateRequest(LearningAutomationTaskCreateRequest):
    pass


class LearningAutomationTaskChannelResponse(LearningAutomationTaskChannelRequest):
    channel_key: str = ""
    channel_title: str = ""
    last_processed_message_id: int | None = None
    last_processed_telegram_message_id: int | None = None


class LearningAutomationTaskTargetResponse(LearningAutomationTaskTargetRequest):
    account_name: str = ""
    platform: str = ""
    status: str = "waiting_account"
    last_success_at: datetime | None = None
    last_error_message: str | None = None


class LearningAutomationTaskResponse(BaseModel):
    id: int
    name: str
    is_enabled: bool
    transfer_policy: str = "automatic"
    backfill_policy: str = "new_messages_only"
    status: str = "paused"
    pending_count: int = 0
    failed_count: int = 0
    last_enqueued_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    channels: list[LearningAutomationTaskChannelResponse] = Field(default_factory=list)
    targets: list[LearningAutomationTaskTargetResponse] = Field(default_factory=list)


class LearningAutomationTaskDeleteResponse(BaseModel):
    task_id: int
    deleted: bool = True
    preserved_resources: bool = True
    preserved_remote_files: bool = True


class LearningAutomationTaskListResponse(BaseModel):
    items: list[LearningAutomationTaskResponse] = Field(default_factory=list)
    total: int = 0


class LearningAutomationTaskProcessRequest(BaseModel):
    message_ids: list[int] = Field(default_factory=list, max_length=5000)
    from_message_id: int | None = Field(default=None, ge=1)
    to_message_id: int | None = Field(default=None, ge=1)
    mode: str = Field(default="checkpoint", max_length=32)
    from_at: datetime | None = None
    to_at: datetime | None = None
    recent_limit: int | None = Field(default=None, ge=1, le=5000)
    dry_run: bool = False


class LearningAutomationReplayRequest(LearningAutomationTaskProcessRequest):
    task_id: int = Field(ge=1)


class LearningAutomationTaskProcessResponse(BaseModel):
    task_id: int
    mode: str = "checkpoint"
    selected_messages: int = 0
    scanned_messages: int = 0
    valid_messages: int = 0
    skipped_messages: int = 0
    message_ids: list[int] = Field(default_factory=list)
    message_previews: list[dict[str, Any]] = Field(default_factory=list)
    dry_run: bool = False
    messages: int = 0
    resources: int = 0
    links: int = 0
    jobs: int = 0
    skipped_existing: int = 0
    skipped: int = 0
    failed: int = 0


class LearningAutomationSupplementRequest(BaseModel):
    mode: str = Field(default="checkpoint", max_length=32)
    from_at: datetime | None = None
    to_at: datetime | None = None
    recent_limit: int | None = Field(default=None, ge=1, le=5000)


class LearningAutomationSupplementPreviewResponse(BaseModel):
    task_id: int
    mode: str
    scanned_messages: int = 0
    selected_messages: int = 0
    valid_messages: int = 0
    skipped_messages: int = 0
    resources: int = 0
    links: int = 0
    message_previews: list[dict[str, Any]] = Field(default_factory=list)


class LearningAutomationSupplementRunResponse(BaseModel):
    id: int
    task_id: int
    mode: str
    status: str
    from_at: datetime | None = None
    to_at: datetime | None = None
    recent_limit: int | None = None
    selected_messages: int = 0
    scanned_messages: int = 0
    valid_messages: int = 0
    skipped_messages: int = 0
    resources: int = 0
    links: int = 0
    jobs: int = 0
    skipped_existing: int = 0
    failed: int = 0
    last_error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    paused_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class LearningAutomationRetryResponse(BaseModel):
    task_id: int
    retried_count: int = 0


class LearningAutomationLogResponse(BaseModel):
    id: int
    stage: str
    level: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    resource_id: int | None = None
    transfer_job_id: int | None = None
    source_message_id: int | None = None
    created_at: datetime | None = None


class LearningAutomationLogListResponse(BaseModel):
    items: list[LearningAutomationLogResponse] = Field(default_factory=list)
    total: int = 0


class LearningAutomationLogClearResponse(BaseModel):
    task_id: int
    deleted_count: int = 0
