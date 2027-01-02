"""Backend message localization: exact-match, parameterized patterns, and API responses."""
from __future__ import annotations

import re
import sys

_i18n = sys.modules[__package__]
DEFAULT_LANG = _i18n.DEFAULT_LANG
normalize_lang = _i18n.normalize_lang

_PLACEHOLDER = re.compile(r'\{([a-zA-Z0-9_]+)\}')
_ITEM_INDEX_RE = re.compile(r'  ·  第 (\d+) 项')

_EXACT_ENTRIES: tuple[tuple[str, str], ...] = (
    # preferences.py
    ('be.pref.invalid_path_format', '路径格式无效'),
    ('be.pref.require_local_full_path', '请指定本机磁盘上的完整路径'),
    ('be.pref.select_original_file', '请选择原始文件'),
    ('be.pref.invalid_location', '无效的位置'),
    ('be.pref.picker_unavailable', '无法打开文件选择器，可直接粘贴路径'),
    ('be.pref.config_unreadable', '设置文件无法读取，请重新确认工具库位置'),
    ('be.pref.invalid_format', '设置格式无效'),
    ('be.pref.saved_file_not_found', '找不到已保存的文件'),
    ('be.pref.settings_changed', '设置已更改，请重新打开设置或重启管理器'),
    ('be.pref.select_celsys_paint', '请选择 CELSYS 的 CLIPStudioPaint.exe'),
    ('be.pref.finish_backup_first', '请先完成备份、校验或恢复'),

    # server.py
    ('be.server.no_local_port', '无法分配浏览器可用的本地端口'),
    ('be.server.invalid_request', '请求格式无效'),
    ('be.server.updating_restarting', '正在更新并重启管理器'),
    ('be.server.restoring_busy', '正在恢复笔刷配置，请稍后再试'),
    ('be.server.library_changed', '工具库刚发生变化，请刷新后重试'),
    ('be.server.incomplete_transfer', '文件传输不完整'),
    ('be.server.updating_or_restoring', '正在更新或恢复，请稍后再试'),
    ('be.server.invalid_request_size', '请求大小无效'),
    ('be.server.operation_failed', '操作未完成，请检查工具库、素材索引或草稿格式'),

    # library.py
    ('be.lib.draft_source_mismatch', '草稿来自另一套工具库，请检查 data 目录'),
    ('be.lib.native_preview_unavailable', '原生预览暂不可用'),
    ('be.lib.catalog_unavailable', '素材索引暂不可用'),
    ('be.lib.draft_modified_externally', '草稿被另一个窗口修改，请先刷新'),
    ('be.lib.pending_restore_found', '发现未完成的恢复，请先检查保护副本'),
    ('be.lib.snapshot_busy', '正在备份或校验，请稍后再试'),
    ('be.lib.dpi_check_failed', '无法确认屏幕缩放，请使用离线草稿'),
    ('be.lib.state_changed', '工具库或草稿刚发生变化，请刷新后重试'),
    ('be.lib.csp_running_or_no_path', 'CSP 正在运行或启动路径不可用'),
    ('be.lib.csp_launch_requested', '已请求启动 CSP'),
    ('be.lib.native_requires_running_default', '仅支持正在运行的 CSP 和当前用户的工具库'),
    ('be.lib.exit_csp_before_write', '请完全退出 CSP 后再写入或恢复，草稿会保留'),
    ('be.lib.csp_layout_changed', 'CSP 布局已改变，请先核对草稿'),
    ('be.lib.invalid_op_count', '操作数量无效'),
    ('be.lib.only_redo_remains', '只剩重做记录。请先核对并放弃旧草稿'),
    ('be.lib.rebased_notice', '已在最新布局重新预演，尚未写回'),
    ('be.lib.restore_precondition', '需要无草稿和重做记录，且工具库须与上次写入时一致'),
    ('be.lib.backup_verify_failed', '备份文件校验失败'),
    ('be.lib.output_mismatch_preview', '生成结果与预览不同'),
    ('be.lib.confirm_changes_first', '请先核对变更并确认'),
    ('be.lib.no_available_op', '没有可用的操作'),
    ('be.lib.draft_step_limit', '草稿已达 1000 步，请先处理已有草稿'),
    ('be.lib.layout_unchanged', '布局没有变化'),
    ('be.lib.preview_expired', '预览已过期'),
    ('be.lib.invalid_material_index', '素材下标无效'),

    # safeio.py
    ('be.io.require_win_snapshot', '需要 Windows 进程快照'),
    ('be.io.cannot_verify_window_pid', '无法确认窗口所属进程'),
    ('be.io.cannot_read_privilege', '无法读取运行权限'),
    ('be.io.unknown_integrity_level', '无法识别完整性级别'),
    ('be.io.windows_only_period', '仅支持 Windows。'),
    ('be.io.db_path_linked', '工具库路径包含链接，已停用应用和恢复。'),
    ('be.io.low_integrity', '管理器以低完整性运行，Windows 不允许写入工具目录。请关闭管理器，再从 Windows 资源管理器打开项目目录中的 CSPBrushManager.exe。'),
    ('be.io.dir_create_denied', 'Windows 拒绝在工具目录创建文件。请检查目录权限或安全软件的拦截记录。'),
    ('be.io.write_access_unknown', '无法确认工具目录的写入权限，已停止操作。'),
    ('be.io.csp_saving_retry', 'CSP 正在保存数据，稍后会自动重试'),
    ('be.io.db_updating_retry', '工具库正在更新，请稍后重试'),
    ('be.io.windows_only', '此版本仅支持 Windows'),
    ('be.io.db_locked', '工具库被占用，未写入。请退出 CSP 并稍后重试'),
    ('be.io.temp_name_collision', '临时文件名称连续冲突，已停止。未替换目标文件。'),
    ('be.io.file_verify_failed', '文件校验失败'),
    ('be.io.exit_paint_before_write', '请完全退出 CLIP STUDIO PAINT 后再写入，草稿会保留'),
    ('be.io.db_dir_linked', '工具库目录使用了链接，已停止写入'),
    ('be.io.layout_unchanged_no_write', '布局没有变化，无需写入'),
    ('be.io.db_changed_not_overwritten', '工具库已发生改变，未覆盖'),
    ('be.io.only_v145_write', '只允许向已验证的 145 版工具库写入'),
    ('be.io.new_file_verify_failed', '新文件校验失败'),
    ('be.io.db_replaced_not_overwritten', '工具库文件已被替换，未覆盖'),

    # layout.py
    ('be.layout.invalid_sqlite', '工具库不是有效的 SQLite 快照'),
    ('be.layout.wal_unsupported', '不支持使用 WAL 格式或尚未完成保存的工具库'),
    ('be.layout.missing_tables', '缺少 CSP 工具表'),
    ('be.layout.extra_triggers', '无法处理带有额外触发器的工具库'),
    ('be.layout.invalid_node_link', '节点链接格式异常'),
    ('be.layout.invalid_name', '名称不能为空、包含控制字符或超过 128 个 UTF-16 单元'),
    ('be.layout.integrity_failed', '工具库完整性校验失败'),
    ('be.layout.foreign_key_failed', '工具库关联校验失败'),
    ('be.layout.invalid_manager_row', '工具库管理记录异常'),
    ('be.layout.blank_or_dup_node_id', '工具库存在空白或重复的节点标识'),
    ('be.layout.cycle_or_depth_error', '工具库存在循环链接、重复节点或无效层级'),
    ('be.layout.invalid_node_name', '工具节点名称格式异常'),
    ('be.layout.invalid_root_link', '工具库根链接异常'),
    ('be.layout.subtool_has_children', '子工具意外包含下级节点'),
    ('be.layout.subtool_missing_variant', '子工具参数引用缺失'),
    ('be.layout.empty_group_or_bad_selection', '工具库包含空分组或选择指向了其他分组'),
    ('be.layout.unreachable_nodes', '工具库中存在无法从根节点访问的工具'),
    ('be.layout.invalid_current_tool', '当前工具引用无效'),
    ('be.layout.require_ops_list', '需要操作列表'),
    ('be.layout.node_missing_reload', '工具或分组已不存在，请重新加载'),
    ('be.layout.op_unsupported_for_node', '不支持对此类节点执行该操作'),
    ('be.layout.cannot_edit_hidden', '无法更改隐藏工具'),
    ('be.layout.invalid_op', '无效操作'),
    ('be.layout.invalid_new_group_id', '新分组标识无效或已被使用'),
    ('be.layout.unsupported_op', '不支持此操作'),
    ('be.layout.invalid_move_list', '移动列表不能为空或包含重复项'),
    ('be.layout.invalid_move_position', '移动位置已经失效'),
    ('be.layout.group_reorder_same_tool', '分组仅可在同一工具内排序'),
    ('be.layout.unknown_columns', '未知的工具库字段，请先验证 CSP 版本兼容性'),
    ('be.layout.written_copy_mismatch', '写入副本与预期布局不一致'),

    # stroke.py
    ('be.stroke.invalid_ref_header', '素材引用头无效'),
    ('be.stroke.invalid_record_length', '素材记录长度无效'),
    ('be.stroke.incomplete_record', '素材记录不完整'),
    ('be.stroke.invalid_name_length', '素材名称长度无效'),
    ('be.stroke.invalid_record_tail', '素材记录尾部无效'),
    ('be.stroke.unrecognized_path', '素材路径无法识别'),
    ('be.stroke.invalid_path_or_size', '素材路径或大小异常'),
    ('be.stroke.exceeds_preview_size', '素材超出预览尺寸'),
    ('be.stroke.invalid_effector_header', '无法识别动态参数头'),
    ('be.stroke.invalid_curve_length', '动态曲线长度无效'),
    ('be.stroke.invalid_curve_points', '动态曲线控制点无效'),
    ('be.stroke.unknown_effector_data', '动态参数含未识别的数据'),

    # updater.py
    ('be.update.invalid_version', '版本号无效'),
    ('be.update.no_user_dir', '无法定位当前用户目录'),
    ('be.update.launch_from_install_dir', '请从原安装目录启动，或重新安装管理器'),
    ('be.update.invalid_install_marker', '安装标记异常，请使用安装包修复管理器'),
    ('be.update.checksum_fetch_failed', '无法获取官方校验清单，请稍后重试'),
    ('be.update.checksum_manifest_mismatch', '校验清单与发布记录不符'),
    ('be.update.checksum_missing_unique', '校验清单缺少唯一的文件记录'),
    ('be.update.invalid_release_info', '无法识别发布信息'),
    ('be.update.invalid_release_tag', '正式版本标记异常'),
    ('be.update.unverified_release_source', '无法确认正式版本来源'),
    ('be.update.missing_sha256', '更新包缺少有效的 SHA-256'),
    ('be.update.untrusted_redirect', '更新源重定向到未知地址'),
    ('be.update.incomplete_response', '服务器没有返回完整文件'),
    ('be.update.metadata_too_large', '版本信息过大'),
    ('be.update.cannot_read_metadata', '无法读取版本信息'),
    ('be.update.mirror_host_denied', '备用节点地址不允许'),
    ('be.update.mirror_unverified_release', '备用节点无法确认发布信息'),
    ('be.update.mirror_consensus_failed', '镜像未能交叉确认版本，请稍后重试'),
    ('be.update.update_dir_linked', '更新目录包含链接或异常文件'),
    ('be.update.invalid_archive_dir', '更新包目录无效'),
    ('be.update.archive_size_limit', '更新包解压大小超限'),
    ('be.update.archive_bad_paths', '更新包包含重复或不允许的路径'),
    ('be.update.archive_missing_files', '更新包缺少必需文件'),
    ('be.update.archive_version_mismatch', '更新包和发布版本不一致'),
    ('be.update.setup_missing_version', '安装包缺少版本信息'),
    ('be.update.setup_unreadable_version', '无法读取安装包版本'),
    ('be.update.setup_incomplete_id', '安装包标识不完整'),
    ('be.update.setup_id_mismatch', '安装包的应用标识或版本不匹配'),
    ('be.update.package_verify_failed', '更新包校验失败，请重新下载'),
    ('be.update.setup_not_portable', '安装包不能作为便携更新解压'),
    ('be.update.download_size_exceeded', '更新包长度超过发布记录'),
    ('be.update.dev_use_git', '开发目录请通过 Git 更新'),
    ('be.update.launcher_exited', '启动器已退出'),
    ('be.update.cannot_verify_runtime', '无法确认更新包运行环境'),
    ('be.update.launcher_exit_timeout', '等待启动器退出超时'),
    ('be.update.channel_or_dir_mismatch', '更新包类型或更新目录不匹配'),
    ('be.update.handoff_failed_kept', '更新包启动检查失败，已保留当前版本'),
    ('be.update.open_from_launcher', '请从启动器打开管理器'),
    ('be.update.prev_update_failed', '上次更新未完成，请检查 .updates 目录后重试'),
    ('be.update.manager_exiting', '管理器正在退出'),
    ('be.update.invalid_option', '更新选项无效'),
    ('be.update.finish_current_update', '请先结束当前更新'),
    ('be.update.version_changed', '版本已变化，请重新检查'),
    ('be.update.handoff_failed_redownload', '更新包启动检查失败，请重新下载'),
    ('be.update.wait_ready_confirm', '请等待更新准备完成并确认版本'),
    ('be.update.unknown_command', '未知更新操作'),
    ('be.update.check_network_failed', '无法检查更新，请检查网络后重试'),
    ('be.update.download_failed', '下载失败，请检查网络和磁盘空间'),

    # snapshots.py
    ('be.snap.exit_csp_before_backup', '请先完全退出 CSP，再备份已保存的笔刷配置。'),
    ('be.snap.require_abs_path', '配置或备份目录必须是明确的绝对路径'),
    ('be.snap.invalid_rel_path', '备份中的相对路径无效'),
    ('be.snap.db_unsupported_or_saving', '数据库格式不支持，或 CSP 正在保存'),
    ('be.snap.db_integrity_failed', '数据库完整性检查失败'),
    ('be.snap.db_pending_write', '数据库有未完成的写入，请退出 CSP 和 CLIP STUDIO 后重试'),
    ('be.snap.missing_db_or_catalog', '缺少笔刷工具库或素材索引，无法确认备份范围'),
    ('be.snap.manifest_invalid_or_large', '备份清单无效或过大'),
    ('be.snap.manifest_source_mismatch', '备份清单与源文件不符'),
    ('be.snap.format_or_count_mismatch', '备份版本或文件数量不符'),
    ('be.snap.entry_name_or_size_mismatch', '备份文件名或大小不符'),
    ('be.snap.archive_missing_core', '备份缺少工具库或素材索引'),
    ('be.snap.core_exceeds_limit', '工具库或索引超出校验范围'),
    ('be.snap.counts_mismatch', '备份的笔刷或素材统计与清单不符'),
    ('be.snap.disk_space_low', '备份磁盘可用空间不足，请先腾出空间'),
    ('be.snap.phase_read_core', '读取工具库和素材索引'),
    ('be.snap.phase_scan_materials', '清点笔尖和纹理'),
    ('be.snap.config_changed_retry', '笔刷配置发生变化，请重试'),
    ('be.snap.case_conflict', '文件名大小写冲突'),
    ('be.snap.place_outside_csp', '请将管理器放在 CSP 数据目录之外'),
    ('be.snap.source_changed_retry', '源文件发生变化，请重试'),
    ('be.snap.source_db_changed_retry', '源数据库发生变化，请重试'),
    ('be.snap.phase_pack', '打包笔刷配置和素材'),
    ('be.snap.phase_verify', '逐项校验备份'),
    ('be.snap.phase_recheck_source', '复核源文件'),
    ('be.snap.source_changed_during_backup', '备份期间源文件发生变化，请重试'),
    ('be.snap.backup_already_exists', '备份文件已存在'),
    ('be.snap.archive_changed_during_verify', '校验期间备份文件已改变'),
    ('be.snap.require_full_profile', '请从完整 CSP 配置目录备份'),
    ('be.snap.same_profile_required', '工具库和素材索引必须来自同一个 CSP 配置目录'),
    ('be.snap.job_already_running', '已有备份或校验任务正在进行'),
    ('be.snap.confirm_backup_first', '请先确认备份'),
    ('be.snap.selected_backup_changed', '所选备份已变化，请重新查看'),
    ('be.snap.exit_csp_before_restore', '恢复之前请先退出 CSP'),
    ('be.snap.recheck_and_confirm_restore', '请重新检查备份并确认本次恢复'),
    ('be.snap.phase_preparing', '正在准备'),
    ('be.snap.phase_cancelling', '正在取消'),
    ('be.snap.no_backups_yet', '还没有备份'),
    ('be.snap.unknown_command', '未知备份操作'),
    ('be.snap.phase_restoring_keep_closed', '正在恢复，请保持 CSP 关闭'),
    ('be.snap.phase_restored', '已恢复'),
    ('be.snap.phase_verified', '已校验'),
    ('be.snap.phase_cancelled', '已取消'),
    ('be.snap.phase_failed', '未完成'),
    ('be.snap.format_error_fallback', '文件格式异常，请检查源数据'),
    ('be.snap.read_failed_fallback', '无法读取笔刷配置或备份包，请检查文件是否完整'),

    # snapshot_restore.py
    ('be.restore.init_csp_prefs', '请先启动并正常退出一次 CSP，以初始化偏好设置'),
    ('be.restore.pref_format_unsupported', '偏好设置格式不受支持'),
    ('be.restore.pref_unknown_trigger', '偏好设置包含未知触发器'),
    ('be.restore.pref_value_unsupported', '偏好值不受支持'),
    ('be.restore.pref_recheck_failed', '偏好值复核失败'),
    ('be.restore.exit_clip_studio', '请完全退出 CLIP STUDIO 和素材管理程序，避免同步期间恢复'),
    ('be.restore.manager_outside_csp', '管理器必须位于 CSP 配置目录外'),
    ('be.restore.unfinished_restore', '检测到未完成的恢复。请先检查 data/restore-pending.json 中的保护副本，暂勿启动 CSP'),
    ('be.restore.clear_draft_before_restore', '恢复前请先处理草稿与重做记录'),
    ('be.restore.cannot_verify_factory', '无法确认 CSP 随附的内置素材。请先修复或初始化同版本 CSP，再恢复备份。'),
    ('be.restore.pending_db_write', '存在未完成的数据库写入，已停止恢复'),
    ('be.restore.target_hardlinks', '目标文件有多个硬链接，已停止恢复'),
    ('be.restore.unsupported_archive_type', '不支持的备份大小或文件类型'),
    ('be.restore.config_file_too_large', '配置文件过大'),
    ('be.restore.archive_missing_materials', '备份缺少原始素材，已禁止恢复'),
    ('be.restore.only_v145', '只支持已验证的 145 版工具库'),
    ('be.restore.phase_verify_archive', '校验备份和原始图层'),
    ('be.restore.phase_compare', '对比现有配置和素材'),
    ('be.restore.config_changed_during_check', '检查期间配置发生变化'),
    ('be.restore.warn_unparseable_db', '现有工具库无法正常解析，恢复前会单独保留原文件。'),
    ('be.restore.db_version_incompatible', '当前工具库与备份版本不兼容'),
    ('be.restore.phase_check_catalog_prefs', '核对素材映射及偏好设置'),
    ('be.restore.material_path_conflict', '现有素材路径与备份冲突，已停止恢复'),
    ('be.restore.warn_shared_materials', '同路径素材的内容会更新，其他引用它们的工具也会受影响。'),
    ('be.restore.warn_workspace_prefs', '包含工作区、快捷键或笔输入设置。'),
    ('be.restore.archive_changed_during_check', '校验期间备份已变化'),
    ('be.restore.archive_changed_recheck', '备份已变化，请重新检查'),
    ('be.restore.manifest_changed', '备份校验清单已变化'),
    ('be.restore.staged_file_verify_failed', '待恢复文件校验失败'),
    ('be.restore.phase_stage_files', '准备恢复文件'),
    ('be.restore.archive_changed', '备份已发生变化'),
    ('be.restore.rollback_source_changed', '保护副本与检查时不同，已停止'),
    ('be.restore.rollback_manifest_error', '保护副本清单错误'),
    ('be.restore.rollback_verify_failed', '保护副本未通过校验，已停止'),
    ('be.restore.target_changed_during_restore', '目标文件在恢复期间发生变化'),
    ('be.restore.rollback_read_verify_failed', '保护副本校验失败'),
    ('be.restore.added_file_changed_before_undo', '新增文件在回退前已改变'),
    ('be.restore.no_changes_or_expired', '没有变更或确认已过期，请重新检查'),
    ('be.restore.phase_check_space', '核对磁盘空间'),
    ('be.restore.backup_file_changed_recheck', '备份文件已改变，请重新检查'),
    ('be.restore.disk_space_low', '恢复或保护副本磁盘空间不足'),
    ('be.restore.phase_recheck_targets', '复核目标文件'),
    ('be.restore.current_changed_recheck', '现有配置或素材已经变化，请重新检查'),
    ('be.restore.phase_create_rollback', '创建并校验保护副本'),
    ('be.restore.phase_apply', '恢复配置和素材'),
    ('be.restore.target_created_externally', '恢复目标已被其他程序创建'),
    ('be.restore.phase_verify_result', '逐项核验恢复结果'),
    ('be.restore.post_verify_failed', '恢复后文件校验失败'),

    # catalog_restore.py
    ('be.catalog.initial_has_folder_tag', '初始素材索引已有文件夹标签，无法安全重建'),
    ('be.catalog.schema_unsupported', '无法安全合并此版本的素材索引，请保留当前配置'),
    ('be.catalog.interpret_id_mismatch', '素材说明表的索引关系不匹配'),
    ('be.catalog.missing_metadata', '素材说明或元数据缺少记录'),
    ('be.catalog.orphan_metadata', '素材说明中存在失效记录'),
    ('be.catalog.incomplete_tag_map', '素材标签关联不完整'),
    ('be.catalog.id_or_path_conflict', '素材编号或目录存在冲突，无法合并索引'),
    ('be.catalog.columns_mismatch', '素材表字段无法对齐'),
    ('be.catalog.dup_tag_title', '目标素材标签存在同名冲突'),
    ('be.catalog.unknown_material_dir', '备份包含无法识别的素材目录'),
    ('be.catalog.dup_builtin_record', '内置素材存在重复记录'),
    ('be.catalog.merged_integrity_failed', '合并后的素材索引校验失败'),
    ('be.catalog.incomplete_merge', '备份的素材索引记录未完整合并'),
    ('be.catalog.read_or_merge_failed', '素材索引无法读取或合并，请检查备份和当前素材库'),

    # csp_native.py, native_plan.py, native_execute.py, native_desktop.py
    ('be.native.cannot_verify_windows', '无法完整核对 CSP 窗口'),
    ('be.native.require_single_window', '请只保留一个可见的 CSP 主窗口'),
    ('be.native.exe_path_mismatch', 'CSP 程序路径不匹配'),
    ('be.native.exe_path_linked', 'CSP 程序路径包含链接'),
    ('be.native.close_popups', '请先关闭 CSP 弹窗和浮动面板'),
    ('be.native.invalid_window_size', 'CSP 主窗口尺寸无效'),
    ('be.native.require_single_process', '请只保留一个 CSP 进程，等待其他实例完全退出'),
    ('be.native.cannot_verify_processes', '无法核对全部 CSP 进程，请使用离线草稿'),
    ('be.native.restore_window_close_popups', '请恢复 CSP 主窗口并关闭弹窗'),
    ('be.native.csp_not_running', 'CSP 未运行，无法实时应用'),
    ('be.native.db_path_unavailable', '工具库路径不可用'),
    ('be.native.csp_saved_different_layout', 'CSP 已保存了不同布局，请刷新并核对草稿'),
    ('be.native.csp_just_saved', 'CSP 刚刚保存了设置，请刷新后重新核对'),
    ('be.native.role_target_group', '移入的分组'),
    ('be.native.role_insert_before', '插到此项之前'),
    ('be.native.role_insert_after', '插到此项之后'),
    ('be.native.hidden_tool_at_end', '末尾有隐藏工具，无法安全定位'),
    ('be.native.role_brush_rename', '要改名的笔刷'),
    ('be.native.role_brush_move', '要移动的笔刷'),
    ('be.native.precondition_failed', '需要 CSP 正在运行、草稿非空且无冲突'),
    ('be.native.untested_csp_version', '当前 CSP 程序版本尚未通过实时测试，请使用离线草稿'),
    ('be.native.plan_preview_mismatch', '实时执行计划与预览不符'),
    ('be.native.instructions', '仅支持停靠的深色笔触列表。排序时两行须同时可见，跨组时两个标签须同时可见。'),
    ('be.native.invalid_op_count', '实时操作数量无效'),
    ('be.native.invalid_op_format', '实时操作格式无效'),
    ('be.native.invalid_rename_fields', '改名参数不完整或包含多余字段'),
    ('be.native.invalid_move_fields', '移动参数不完整或包含多余字段'),
    ('be.native.duplicate_brushes', '请指定不重复的笔刷'),
    ('be.native.unsupported_live_op', '实时操作仅支持笔刷改名、组内排序和移至已有分组'),
    ('be.native.unverified_db_version', '当前工具库版本尚未验证，请勿使用实时操作'),
    ('be.native.single_tool_only', '实时操作只能涉及同一工具下的分组'),
    ('be.native.duplicate_name_in_group', '同组已有同名子工具，请先调整名称再实时应用'),
    ('be.native.invalid_insert_anchor', '插入位置与分组不一致，或落在移动项中'),
    ('be.native.source_group_keep_visible', '每次拖动后原分组都须保留一个可见子工具'),
    ('be.native.no_layout_change', '布局没有变化，无需执行实时操作'),
    ('be.native.plan_mismatch_stopped', '原生操作与草稿预览不一致，已停止'),
    ('be.native.another_manager_running', '另一个管理器正在执行实时操作'),
    ('be.native.backup_or_db_linked', '备份或工具库路径包含链接'),
    ('be.native.backup_inside_db_dir', '备份目录不得位于 CSP 工具库中'),
    ('be.native.changed_before_exec', '操作前内容已变更，请核对后重新预检'),
    ('be.native.pre_exec_backup_verify_failed', '实时操作前的备份校验失败'),
    ('be.native.reconfirm_preview', '请重新核对实时操作，确认仅对本次预览有效'),
    ('be.native.window_or_exe_changed', 'CSP 窗口或程序已改变，请重新预检'),
    ('be.native.draft_modified_other_window', '草稿已被另一窗口修改'),
    ('be.native.saved_mismatch_preview', '保存结果与预演不一致'),
    ('be.native.exec_verified_ok', 'CSP 已保存，逐项核对通过'),
    ('be.native.exec_interrupted', '操作中断'),
    ('be.native.db_temp_unavailable', '工具库暂不可用'),
    ('be.native.remaining_draft_recheck', '剩余草稿需要重新核对'),
    ('be.native.layout_changed_after_verify', '核验后布局又发生了变化，请检查 CSP 和草稿'),
    ('be.native.highlight_not_found', '未识别选中高亮，请单击对应笔刷或分组后在中间按 F8'),
    ('be.native.item_bounds_unclear', '未能确认条目边界，请将指针停在所选条目的中间'),
    ('be.native.selection_unrecognized', '无法识别当前选区'),
    ('be.native.item_too_narrow', '所选条目过窄或位置不明，请展开面板并重新定位'),
    ('be.native.require_win64', '实时应用需要 64 位 Windows'),
    ('be.native.hotkey_register_failed', '无法独占 F8 或 Esc，已停止'),
    ('be.native.expand_csp_window', '请展开 CSP 主窗口'),
    ('be.native.cannot_create_prompt', '无法创建定位提示'),
    ('be.native.cannot_create_label', '无法创建定位标签'),
    ('be.native.stopped_by_esc', '已按 Esc 停止'),
    ('be.native.cannot_read_cursor', '无法读取指针'),
    ('be.native.window_changed_or_hung', 'CSP 窗口改变或未响应'),
    ('be.native.modifier_key_detected', '检测到修饰键，已停止'),
    ('be.native.focus_or_popup_changed', 'CSP 失去焦点或弹窗状态改变'),
    ('be.native.mouse_button_held', '检测到鼠标按键占用'),
    ('be.native.cursor_not_on_csp', '指针处并非已验证的 CSP 主窗口'),
    ('be.native.cursor_disturbed', '指针受干扰，已停止'),
    ('be.native.instance_changed', 'CSP 实例、窗口或布局已改变'),
    ('be.native.focus_switch_failed', '无法安全切换焦点，请核对 CSP 后重试'),
    ('be.native.focus_lost_locating', '定位时 CSP 失去焦点'),
    ('be.native.f8_not_released', 'F8 未释放'),
    ('be.native.click_then_press_f8', '请在提示出现后单击目标，保持指针位置再按 F8'),
    ('be.native.cursor_moved_locating', '定位时指针已移动'),
    ('be.native.locate_timeout', '定位超时，已停止'),
    ('be.native.expected_layout_not_saved', 'CSP 未保存预期布局'),
    ('be.native.focus_switched_verifying', '核对期间焦点被切换'),
    ('be.native.layout_mismatch_check_csp', '布局与预演不一致，请核对 CSP'),
    ('be.native.selected_id_mismatch', 'CSP 当前选中项与目标 ID 不一致'),
    ('be.native.cursor_moved_after_confirm', '确认后指针已移动'),
    ('be.native.item_moved_verifying', '选中项在核对时移动了'),
    ('be.native.csp_saved_again', '操作前 CSP 再次保存了数据'),
    ('be.native.target_landmark_changed', '目标文字或图标已改变，无法确认投放位置，请保持面板固定'),
    ('be.native.popup_lost_focus', '弹窗失去焦点'),
    ('be.native.menu_or_dialog_not_found', '未能确认 CSP 的工具菜单或工具设置窗口'),
    ('be.native.keyboard_input_incomplete', '键盘输入未完成，请核对 CSP'),
    ('be.native.cursor_moved_before_rename', '改名前指针已移动'),
    ('be.native.tool_menu_bounds_invalid', '工具菜单的位置或尺寸异常'),
    ('be.native.tool_dialog_bounds_invalid', '工具设置窗口尺寸异常'),
    ('be.native.changed_during_rename_input', '名称输入期间窗口或指针已改变'),
    ('be.native.rows_position_mismatch', '两行位置不匹配，请确保同时可见且列表未滚动'),
    ('be.native.cursor_moved_before_drag', '拖动前指针已移动'),
    ('be.native.target_already_marked', '目标位置已有相似标记，无法确认投放位置'),
    ('be.native.drag_interrupted', '拖动受到干扰'),
    ('be.native.drop_feedback_not_found', '未识别预期插入线或目标组边框，已取消拖动'),
    ('be.native.drop_target_changed', '投放位置已变动'),

    # brushworkshop/__init__.py
    ('be.ws.dir_unavailable', '工坊目录不可用或指向其他位置'),
    ('be.ws.finish_custom_tip', '请先完成自绘笔尖'),
    ('be.ws.local_asset_changed', '本地素材快照已变化'),
    ('be.ws.local_file_too_large', '本地工坊文件过大'),
    ('be.ws.reselect_abr', '请重新选择 ABR 文件'),
    ('be.ws.select_valid_abr_preset', '请选择有效的 ABR 预设'),
    ('be.ws.local_group_changed', '本地工具组已变化'),
    ('be.ws.group_brush_not_found', '找不到工具组内的笔刷'),
    ('be.ws.select_brush', '请选择笔刷'),
    ('be.ws.brush_snapshot_changed', '笔刷快照不完整或已变化'),
    ('be.ws.source_brush_not_found', '找不到来源笔刷，请重新选择'),
    ('be.ws.select_pen_or_brush', '请选择钢笔或画笔类子工具'),
    ('be.ws.missing_source_params', '缺少来源笔刷参数'),
    ('be.ws.missing_stock_material', '该 .sut 依赖 CSP 自带素材，当前工具库中未找到对应的原生素材'),
    ('be.ws.replace_requires_sut', '替换素材须使用已注册的 .sut 文件'),
    ('be.ws.invalid_recipe', '笔刷配方无效'),
    ('be.ws.invalid_preview_dpi', '试画分辨率须在 1 至 2400 dpi 之间'),
    ('be.ws.sut_no_image_tip', '这个 .sut 没有已注册的图像笔尖'),
    ('be.ws.reattach_requires_sut', '接回笔尖须使用已注册的 .sut 文件'),
    ('be.ws.select_one_texture', '请选择一张纸张纹理'),
    ('be.ws.invalid_texture_flag', '纹理开关无效'),
    ('be.ws.tip_order_mismatch', '笔尖顺序与笔刷来源不匹配，请还原笔尖列表'),
    ('be.ws.material_id_conflict', '两支笔刷的素材标识冲突'),
    ('be.ws.reattach_before_cross', '先将自绘笔尖接回 .sut，再作为杂交来源'),
    ('be.ws.select_source_b', '请先选择来源 B'),
    ('be.ws.no_variable_diff', '可变参数都相同或已锁定，请换一支来源或解锁参数组'),
    ('be.ws.select_tip_or_texture', '请选择笔尖或纹理'),
    ('be.ws.invalid_palette_filter', '素材筛选条件无效'),
    ('be.ws.unnamed_tip', '未命名笔尖'),
    ('be.ws.unnamed_texture', '未命名纹理'),
    ('be.ws.material_list_changed', '素材列表已变化，请重新选择'),
    ('be.ws.selected_materials_too_large', '选中的原生素材过大，请减少数量'),
    ('be.ws.custom_tip', '自绘笔尖'),
    ('be.ws.tip_source_not_found', '找不到笔尖来源'),
    ('be.ws.materials_limit_exceeded', '笔尖或纹理总量超限，请减少素材数量'),
    ('be.ws.select_group_brushes', '请选择 1 至 128 支不同的笔刷'),
    ('be.ws.reattach_before_group', '先将自绘笔尖接回 .sut，再加入工具组'),
    ('be.ws.group_materials_limit', '工具组素材总量超限，请减少笔刷数量'),
    ('be.ws.export_custom_via_abr', '先将自绘笔尖作为 ABR 载入 CSP，再导出 .sut 并接回笔尖'),
    ('be.ws.unsupported_export_format', '该笔尖不支持所选格式'),
    ('be.ws.export_brush_first', '请先导出笔刷'),
    ('be.ws.invalid_project_id', '笔刷配方编号无效'),
    ('be.ws.unknown_recipe_schema', '无法识别这个配方版本'),
    ('be.ws.invalid_recipe_tip_id', '配方中的笔尖编号无效'),
    ('be.ws.tip_snapshot_changed', '笔尖快照已变化'),
    ('be.ws.unknown_command', '未知的工坊操作'),

    # brushworkshop/sut.py
    ('be.sut.invalid_name_length', '请输入 1 至 96 个字符的笔刷名'),
    ('be.sut.invalid_name_chars', '笔刷名包含无效字符'),
    ('be.sut.too_many_tips', '笔尖数量过多'),
    ('be.sut.invalid_tip_info', '笔尖素材信息无效'),
    ('be.sut.cannot_read_refs', '无法读取笔尖或纹理引用'),
    ('be.sut.tip_preview_invalid', '笔尖预览图过大或为空'),
    ('be.sut.tip_dimensions_exceeded', '笔尖图像尺寸超限'),
    ('be.sut.custom_tip_max_px', '自绘笔尖最大为 2048 px'),
    ('be.sut.draw_tip_first', '请先画一个笔尖'),
    ('be.sut.cannot_read_tip_png', '无法读取笔尖 PNG'),
    ('be.sut.invalid_material_ref', '素材引用无效'),
    ('be.sut.submaterial_id_mismatch', '子素材编号与目录不匹配'),
    ('be.sut.missing_submaterial_id', '缺少子素材编号'),
    ('be.sut.invalid_archive_size', '素材包大小无效'),
    ('be.sut.invalid_archive_tail', '素材包尾部无效'),
    ('be.sut.unsupported_archive_entry', '素材包包含不支持的项目'),
    ('be.sut.tip_preview_too_large', '笔尖预览图过大'),
    ('be.sut.missing_layer_or_thumb', '素材缺少原生图层或缩略图'),
    ('be.sut.invalid_material_dir', '素材目录无效'),
    ('be.sut.invalid_submaterial_dir', '子素材所在目录无效'),
    ('be.sut.material_file_linked', '素材文件指向其他目录'),
    ('be.sut.missing_native_material', '缺少笔尖或纹理的原生素材，请从 CSP 导出对应的 .sut'),
    ('be.sut.archive_size_exceeded', '素材包超出大小限制'),
    ('be.sut.invalid_table_schema', '工具表结构无效'),
    ('be.sut.unknown_tool_table', '无法识别工具表'),
    ('be.sut.row_count_exceeded', '工具、参数或素材数量超出限制'),
    ('be.sut.invalid_blob_param', '工具二进制参数无效'),
    ('be.sut.brush_data_exceeded', '笔刷数据超出限制'),
    ('be.sut.invalid_name_or_path', '工具名称或路径无效'),
    ('be.sut.invalid_numeric_value', '笔刷数值无效'),
    ('be.sut.invalid_int_param', '笔刷整数参数无效'),
    ('be.sut.dup_or_missing_node_id', '子工具标识重复或缺失'),
    ('be.sut.incomplete_node_ref', '子工具引用不完整'),
    ('be.sut.unknown_tool_group', '无法识别工具组'),
    ('be.sut.group_cycle_or_missing', '工具组中含有循环、嵌套或缺失的工具'),
    ('be.sut.group_unlinked_subtool', '工具组中有未连接的子工具'),
    ('be.sut.only_csp_tool_files', '只支持 CSP 工具或工具组文件'),
    ('be.sut.missing_csp_tables', '文件缺少 CSP 工具表'),
    ('be.sut.select_drawing_group', '请选择绘制工具组'),
    ('be.sut.invalid_or_dup_variant_id', '工具参数编号无效或重复'),
    ('be.sut.incomplete_group_material_index', '工具组的素材索引不完整'),
    ('be.sut.dup_or_invalid_material_id', '重复或无效的素材标识'),
    ('be.sut.no_paintable_params', '文件没有可绘制的笔刷参数'),
    ('be.sut.missing_embedded_materials', '文件缺少笔尖或纹理素材，请从 CSP 重新导出'),
    ('be.sut.require_single_sut', '请使用单个 .sut 笔刷'),
    ('be.sut.integrity_check_failed', '笔刷文件完整性检查失败'),
    ('be.sut.cannot_read_structure', '无法读取该工具文件的结构或素材'),
    ('be.sut.only_drawing_brushes', '仅支持绘制笔刷'),
    ('be.sut.max_brushes_per_group', '每组最多 128 支笔刷'),
    ('be.sut.primary_tip_seq_limit', '主笔尖引用超过 64 KiB，请精简序列后再导出'),
    ('be.sut.dual_tip_seq_limit', '第二笔尖引用超过 64 KiB，请精简序列后再导出'),
    ('be.sut.export_verify_failed', '导出校验失败'),

    # brushworkshop/abr.py
    ('be.abr.require_gray_tip', '需要 1 至 2048 px 的灰度笔尖'),
    ('be.abr.incomplete_data', 'ABR 数据不完整'),
    ('be.abr.text_too_long', 'ABR 文本过长'),
    ('be.abr.field_name_too_long', 'ABR 字段名过长'),
    ('be.abr.too_many_params', 'ABR 参数数量过多'),
    ('be.abr.nesting_too_deep', 'ABR 参数嵌套过深'),
    ('be.abr.unsupported_descriptor', '不支持的 ABR 描述符'),
    ('be.abr.rle_row_too_long', 'ABR 压缩行过长'),
    ('be.abr.rle_row_incomplete', 'ABR 压缩行不完整'),
    ('be.abr.unsupported_tip_size_or_depth', 'ABR 笔尖尺寸或位深不受支持'),
    ('be.abr.tip_uncompressed_too_large', 'ABR 笔尖解压后过大'),
    ('be.abr.unsupported_compression', '无法解码这种 ABR 压缩方式'),
    ('be.abr.empty_tip', 'ABR 笔尖为空'),
    ('be.abr.invalid_file_size', 'ABR 文件大小无效'),
    ('be.abr.unsupported_version', '仅支持 ABR 6、7、9、10 版的采样或圆形笔刷'),
    ('be.abr.invalid_section', 'ABR 分区无效'),
    ('be.abr.too_many_tips', 'ABR 笔尖数量超限'),
    ('be.abr.duplicate_tip_id', 'ABR 笔尖编号重复'),
    ('be.abr.too_many_presets', 'ABR 预设过多'),
    ('be.abr.select_valid_abr_count', '请选择含 1 至 256 支采样笔刷或圆笔的 ABR'),

    # brushworkshop/model.py
    ('be.model.param_out_of_range', '笔刷参数超出范围'),
    ('be.model.curve_point_count', '动态曲线需要 2 至 16 个控制点'),
    ('be.model.invalid_curve_point', '动态曲线点无效'),
    ('be.model.curve_monotonic_range', '曲线须覆盖 0 至 100%，横坐标须递增'),
    ('be.model.invalid_dynamic_input', '动态输入无效'),
    ('be.model.unknown_dynamic_param', '无法识别动态输入参数'),
    ('be.model.speed_only_for_velocity', '仅速度通道支持速度设置'),
    ('be.model.random_no_curve', '随机变化不使用曲线'),
    ('be.model.invalid_pressure_curve', '压感曲线设置无效'),
    ('be.model.incomplete_source_dynamics', '原笔刷的动态参数不完整'),
    ('be.model.unsupported_dynamics_version', '暂不支持编辑该版本的动态参数'),
    ('be.model.round_tip', '圆形笔尖'),
    ('be.model.invalid_taper', '起收笔设置无效'),
    ('be.model.unsupported_taper_version', '无法编辑此版本的起收笔设置'),
    ('be.model.invalid_taper_target', '起收笔目标无效'),
    ('be.model.invalid_rotation_mode', '笔尖旋转方式无效'),
    ('be.model.invalid_recipe', '配方无效'),
    ('be.model.invalid_source_or_groups', '笔刷来源或杂交分组无效'),
    ('be.model.select_second_brush', '请选择第二支笔刷'),
    ('be.model.merge_tips_requires_images', '合并笔尖需要两支都有图像笔尖的画笔'),
    ('be.model.merged_tips_too_many', '合并后的笔尖数量过多'),
    ('be.model.invalid_param_settings', '参数设置无效'),
    ('be.model.unsupported_brush_setting', '不支持的笔刷设置'),
    ('be.model.unsupported_pressure_channel', '不支持的压感通道'),
    ('be.model.invalid_dynamic_settings', '动态设置无效'),
    ('be.model.unsupported_dynamic_channel', '不支持的动态通道'),
)

_PATTERN_ENTRIES: tuple[tuple[str, str, re.Pattern[str], tuple[str, ...], frozenset[str]], ...] = (
    ('be.pref.choose_file', '选择 {name}', re.compile(r'^选择 (.+)$'), ('name',), frozenset()),
    ('be.pref.file_not_found_in_location', '所选位置没有找到 {name}',
     re.compile(r'^所选位置没有找到 (.+)$'), ('name',), frozenset()),
    ('be.pref.cannot_read_selected_db', '无法读取所选工具库，请核对 EditImageTool.todb。{error}',
     re.compile(r'^无法读取所选工具库，请核对 EditImageTool\.todb。(.*)$', re.S), ('error',), frozenset({'error'})),
    ('be.server.cannot_open_browser', '无法打开默认浏览器，请访问 {url}',
     re.compile(r'^无法打开默认浏览器，请访问 (.+)$'), ('url',), frozenset()),
    ('be.server.max_brush_file_size', '单个笔刷文件最大为 {mib} MiB',
     re.compile(r'^单个笔刷文件最大为 (\d+) MiB$'), ('mib',), frozenset()),
    ('be.lib.steps_matched', '{count} 步已由 CSP 完成',
     re.compile(r'^(\d+) 步已由 CSP 完成$'), ('count',), frozenset()),
    ('be.lib.rename_remaining', '重命名剩余 {count} 项',
     re.compile(r'^重命名剩余 (\d+) 项$'), ('count',), frozenset()),
    ('be.lib.names_updated', '{count} 项名称已在 CSP 中更新',
     re.compile(r'^(\d+) 项名称已在 CSP 中更新$'), ('count',), frozenset()),
    ('be.lib.db_not_found', '找不到工具库 {path}',
     re.compile(r'^找不到工具库 (.+)$'), ('path',), frozenset()),
    ('be.lib.written_cleanup_failed', '工具库已写入。草稿清理或刷新失败，请勿重复提交。备份位于 {path}',
     re.compile(r'^工具库已写入。草稿清理或刷新失败，请勿重复提交。备份位于 (.+)$'), ('path',), frozenset()),
    ('be.io.write_access_unknown_code', '无法确认工具目录的写入权限，已停止操作。 Windows {code}',
     re.compile(r'^无法确认工具目录的写入权限，已停止操作。 Windows (\d+)$'), ('code',), frozenset()),
    ('be.io.regular_file_not_found', '找不到普通文件 {name}',
     re.compile(r'^找不到普通文件 (.+)$'), ('name',), frozenset()),
    ('be.io.temp_file_denied', '无法在以下目录创建临时文件，系统拒绝访问。未替换目标文件。{path}',
     re.compile(r'^无法在以下目录创建临时文件，系统拒绝访问。未替换目标文件。(.+)$'), ('path',), frozenset()),
    ('be.io.write_not_started', '写入未开始，工具库未替换，草稿已保留。{error} 备份位于 {path}',
     re.compile(r'^写入未开始，工具库未替换，草稿已保留。(.*) 备份位于 (.+)$', re.S), ('error', 'path'), frozenset({'error'})),
    ('be.io.changed_after_replace', '替换后文件发生变化，请检查备份 {path}',
     re.compile(r'^替换后文件发生变化，请检查备份 (.+)$'), ('path',), frozenset()),
    ('be.io.written_record_incomplete', '工具库已写入，备份记录未完成。原始文件保存在 {path}',
     re.compile(r'^工具库已写入，备份记录未完成。原始文件保存在 (.+)$'), ('path',), frozenset()),
    ('be.layout.read_or_verify_failed', '无法读取或校验工具库，{error}',
     re.compile(r'^无法读取或校验工具库，(.*)$', re.S), ('error',), frozenset({'error'})),
    ('be.layout.group_keep_one', '分组「{name}」至少要保留一个子工具',
     re.compile(r'^分组「(.+)」至少要保留一个子工具$', re.S), ('name',), frozenset()),
    ('be.layout.group_need_visible', '分组「{name}」需要一个可见子工具',
     re.compile(r'^分组「(.+)」需要一个可见子工具$', re.S), ('name',), frozenset()),
    ('be.update.missing_verifiable_asset', '发布页缺少可校验的更新文件 {name}',
     re.compile(r'^发布页缺少可校验的更新文件 (.+)$'), ('name',), frozenset()),
    ('be.update.cannot_restore_files', '未能恢复 {files}',
     re.compile(r'^未能恢复 (.+)$'), ('files',), frozenset()),
    ('be.update.http_error', '无法获取更新（HTTP {code}）',
     re.compile(r'^无法获取更新（HTTP (\d+)）$'), ('code',), frozenset()),
    ('be.snap.cannot_backup_link', '不能备份链接或特殊文件\u3000{path}',
     re.compile(r'^不能备份链接或特殊文件\u3000(.+)$'), ('path',), frozenset()),
    ('be.snap.file_verify_failed', '文件校验失败\u3000{name}',
     re.compile(r'^文件校验失败\u3000(.+)$'), ('name',), frozenset()),
    ('be.restore.pref_version_mismatch', '偏好设置版本不同，无法安全合并 {name}',
     re.compile(r'^偏好设置版本不同，无法安全合并 (.+)$'), ('name',), frozenset()),
    ('be.restore.unrecognized_path', '备份含未识别的配置或素材路径，已停止恢复\u3000{path}',
     re.compile(r'^备份含未识别的配置或素材路径，已停止恢复\u3000(.+)$'), ('path',), frozenset()),
    ('be.restore.factory_material_mismatch', '内置素材版本与备份不同，已停止恢复\u3000{name}',
     re.compile(r'^内置素材版本与备份不同，已停止恢复\u3000(.+)$'), ('name',), frozenset()),
    ('be.restore.interrupted_check_rollback', '恢复中断，请勿启动 CSP 或重复提交。请检查保护副本 {path}',
     re.compile(r'^恢复中断，请勿启动 CSP 或重复提交。请检查保护副本 (.+)$'), ('path',), frozenset()),
    ('be.restore.failed_reverted', '恢复未完成，已撤回本次改动。{error} 保护副本位于 {path}',
     re.compile(r'^恢复未完成，已撤回本次改动。(.*) 保护副本位于 (.+)$', re.S), ('error', 'path'), frozenset({'error'})),
    ('be.native.item_index', '第 {index} 项',
     re.compile(r'^第 (\d+) 项$'), ('index',), frozenset()),
    ('be.native.max_ops_batch', '一次最多执行 {max} 个原生操作，请分批处理',
     re.compile(r'^一次最多执行 (\d+) 个原生操作，请分批处理$'), ('max',), frozenset()),
    ('be.native.exec_interrupted_type', '操作中断，请核对 CSP 窗口和草稿（{type}）',
     re.compile(r'^操作中断，请核对 CSP 窗口和草稿（([^）]+)）$'), ('type',), frozenset()),
    ('be.native.remaining_ops', '剩余实时操作 · {count} 项',
     re.compile(r'^剩余实时操作 · (\d+) 项$'), ('count',), frozenset()),
    ('be.native.verified_readback_failed', '已核验 {count} 项，最终回读未完成。请勿重复执行。备份位于 {path}。{error}',
     re.compile(r'^已核验 (\d+) 项，最终回读未完成。请勿重复执行。备份位于 ([^。]+)。(.*)$', re.S),
     ('count', 'path', 'error'), frozenset({'error'})),
    ('be.ws.select_texture_or_max_tips', '请选择一张纹理或最多 {max} 个笔尖',
     re.compile(r'^请选择一张纹理或最多 (\d+) 个笔尖$'), ('max',), frozenset()),
    ('be.ws.append_tips_max', '请在已有图像笔尖后追加，总数最多 {max} 个',
     re.compile(r'^请在已有图像笔尖后追加，总数最多 (\d+) 个$'), ('max',), frozenset()),
    ('be.sut.select_valid_file_max', '请选择完整的 .sut 或 .sutg 文件，最大 {mib} MiB',
     re.compile(r'^请选择完整的 \.sut 或 \.sutg 文件，最大 (\d+) MiB$'), ('mib',), frozenset()),
    ('be.sut.brush_seq_warning', '{name} · {warning}',
     re.compile(r'^(.+) · ((?:主笔尖|第二笔尖)引用超过 64 KiB，请精简序列后再导出)$', re.S),
     ('name', 'warning'), frozenset({'warning'})),
    ('be.sut.materials_total_limit', '笔刷素材总量超过 {mib} MiB',
     re.compile(r'^笔刷素材总量超过 (\d+) MiB$'), ('mib',), frozenset()),
)

_RESTORE_WARNINGS: tuple[tuple[str, str], ...] = (
    ('be.restore.warn_unparseable_db', '现有工具库无法正常解析，恢复前会单独保留原文件。'),
    ('be.restore.warn_shared_materials', '同路径素材的内容会更新，其他引用它们的工具也会受影响。'),
    ('be.restore.warn_workspace_prefs', '包含工作区、快捷键或笔输入设置。'),
)

_EXACT: dict[str, str] = {zh: key for key, zh in _EXACT_ENTRIES}
_ZH_BY_KEY: dict[str, str] = {
    **{key: zh for key, zh in _EXACT_ENTRIES},
    **{key: zh for key, zh, _, _, _ in _PATTERN_ENTRIES},
}


def _interpolate(template: str, variables: dict[str, object]) -> str:
    if not variables:
        return template
    return _PLACEHOLDER.sub(
        lambda m: str(variables[m.group(1)]) if m.group(1) in variables else m.group(0),
        template,
    )


def tr(key: str, lang: str = DEFAULT_LANG, fallback: str | None = None, **variables) -> str:
    active = normalize_lang(lang)
    if active == DEFAULT_LANG:
        template = fallback if fallback is not None else _ZH_BY_KEY.get(key)
        if template is None:
            template = _i18n.load_catalog(DEFAULT_LANG).get(key, key)
        return _interpolate(template, variables)
    template = _i18n.load_catalog(active).get(key)
    if template is None:
        template = _i18n.load_catalog(DEFAULT_LANG).get(key)
    if template is None:
        template = fallback if fallback is not None else _ZH_BY_KEY.get(key, key)
    return _interpolate(template, variables)


def _localize_restore_warning(text: str, lang: str) -> str | None:
    rest = text
    parts = []
    for key, zh in _RESTORE_WARNINGS:
        if rest.startswith(zh):
            parts.append(tr(key, lang, zh))
            rest = rest[len(zh):]
    if parts and not rest:
        sep = '' if lang in (DEFAULT_LANG, 'ja') else ' '
        return sep.join(parts)
    return None


def localize_backend(text, lang: str = DEFAULT_LANG, *, _depth: int = 0):
    if not isinstance(text, str) or not text:
        return text
    active = normalize_lang(lang)
    if active == DEFAULT_LANG or _depth > 4:
        return text
    key = _EXACT.get(text)
    if key is not None:
        return tr(key, active, text)
    warning = _localize_restore_warning(text, active)
    if warning is not None:
        return warning
    for key, zh_template, pattern, names, recursive in _PATTERN_ENTRIES:
        match = pattern.match(text)
        if match is None:
            continue
        values = {}
        for name, raw in zip(names, match.groups()):
            if name in recursive and raw:
                values[name] = localize_backend(raw, active, _depth=_depth + 1)
            else:
                values[name] = raw
        return tr(key, active, zh_template, **values)
    return text


def _localize_library_state(state: dict, lang: str) -> dict:
    out = dict(state)
    for field in ('writeBlock', 'matched', 'notice'):
        if isinstance(out.get(field), str) and out[field]:
            out[field] = localize_backend(out[field], lang)
    if isinstance(out.get('warnings'), list) and out['warnings']:
        out['warnings'] = [localize_backend(item, lang) for item in out['warnings']]
    if isinstance(out.get('steps'), list) and out['steps']:
        steps = []
        changed = False
        for step in out['steps']:
            if isinstance(step, dict) and isinstance(step.get('label'), str):
                localized = localize_backend(step['label'], lang)
                if localized != step['label']:
                    steps.append({**step, 'label': localized})
                    changed = True
                    continue
            steps.append(step)
        if changed:
            out['steps'] = steps
    if isinstance(out.get('nativeResult'), dict):
        native = dict(out['nativeResult'])
        if isinstance(native.get('message'), str) and native['message']:
            native['message'] = localize_backend(native['message'], lang)
        out['nativeResult'] = native
    return out


def _localize_native_plan(plan: dict, lang: str) -> dict:
    out = dict(plan)
    if isinstance(out.get('instructions'), str) and out['instructions']:
        out['instructions'] = localize_backend(out['instructions'], lang)
    if isinstance(out.get('targets'), list):
        targets = []
        for item in out['targets']:
            if not isinstance(item, dict):
                targets.append(item)
                continue
            entry = dict(item)
            role = entry.get('role', '')
            localized_role = localize_backend(role, lang) if isinstance(role, str) and role else role
            entry['role'] = localized_role
            label = entry.get('label', '')
            if isinstance(label, str) and isinstance(role, str) and role and label.startswith(role + ' · '):
                rest = label[len(role) + 3:]
                rest = _ITEM_INDEX_RE.sub(
                    lambda m: '  ·  ' + tr('be.native.item_index', lang, '第 {index} 项', index=m.group(1)),
                    rest,
                )
                entry['label'] = localized_role + ' · ' + rest
            targets.append(entry)
        out['targets'] = targets
    return out


def localize_response(cmd: str, result, lang: str = DEFAULT_LANG):
    active = normalize_lang(lang)
    if active == DEFAULT_LANG or not isinstance(result, dict):
        return result
    if cmd.startswith('update_'):
        out = dict(result)
        for field in ('error', 'installBlock'):
            if isinstance(out.get(field), str) and out[field]:
                out[field] = localize_backend(out[field], active)
        return out
    if cmd in ('settings', 'settings_save'):
        out = dict(result)
        if isinstance(out.get('warning'), str) and out['warning']:
            out['warning'] = localize_backend(out['warning'], active)
        if isinstance(out.get('library'), dict):
            out['library'] = _localize_library_state(out['library'], active)
        return out
    if cmd.startswith('snapshot_'):
        out = dict(result)
        if isinstance(out.get('job'), dict):
            job = dict(out['job'])
            for field in ('phase', 'error'):
                if isinstance(job.get(field), str) and job[field]:
                    job[field] = localize_backend(job[field], active)
            if isinstance(job.get('result'), dict) and isinstance(job['result'].get('warning'), str) and job['result']['warning']:
                res = dict(job['result'])
                res['warning'] = localize_backend(res['warning'], active)
                job['result'] = res
            out['job'] = job
        return out
    if cmd == 'native_plan':
        return _localize_native_plan(result, active)
    if cmd == 'workshop_palette':
        out = dict(result)
        if isinstance(out.get('items'), list):
            out['items'] = [
                {**item, 'name': localize_backend(item['name'], active)}
                if isinstance(item, dict) and item.get('name') in ('未命名笔尖', '未命名纹理')
                else item
                for item in out['items']
            ]
        return out
    if cmd == 'workshop_preview':
        out = dict(result)
        if isinstance(out.get('exportWarning'), str) and out['exportWarning']:
            out['exportWarning'] = localize_backend(out['exportWarning'], active)
        for field in ('baseName', 'partnerName'):
            if out.get(field) == '圆形笔尖':
                out[field] = localize_backend('圆形笔尖', active)
        if isinstance(out.get('labels'), list) and out['labels'] and isinstance(out['labels'][0], list):
            first = [localize_backend('自绘笔尖', active) if x == '自绘笔尖' else x for x in out['labels'][0]]
            out['labels'] = [first, *out['labels'][1:]]
        return out
    if cmd == 'workshop_open':
        out = dict(result)
        for field in ('baseName', 'partnerName'):
            if out.get(field) == '圆形笔尖':
                out[field] = localize_backend('圆形笔尖', active)
        return out
    if cmd in ('load', 'refresh', 'poll', 'launch', 'edit', 'undo', 'redo', 'discard',
               'rebase', 'export', 'commit', 'restore', 'native_apply'):
        return _localize_library_state(result, active)
    return result


def source_catalog() -> dict[str, str]:
    """Return the authoritative zh-CN key->text map for all backend localization keys."""
    return dict(_ZH_BY_KEY)
