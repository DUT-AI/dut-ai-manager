import { useMemo, useState } from 'react';
import { Alert, Button, Checkbox, Divider, Grid, message, Modal, Spin, Tag, Typography } from 'antd';
import { SaveOutlined } from '@ant-design/icons';
import { usePermissions, useRole, useSetRolePermissions } from '../hooks/useRbac';
import type { PermissionResponse } from '../types/rbac.types';

const { Text, Title } = Typography;

interface RolePermissionModalProps {
    open: boolean;
    roleId: number | null;
    roleName?: string;
    onClose: () => void;
}

interface PermissionGroup {
    resource: string;
    permissions: PermissionResponse[];
}

export const RolePermissionModal = ({
    open,
    roleId,
    roleName,
    onClose,
}: RolePermissionModalProps) => {
    const screens = Grid.useBreakpoint();

    // Lazy load role with permissions only when modal is open
    const { data: roleDetail, isLoading: roleLoading } = useRole(roleId, open);
    const { data: permissions = [], isLoading: permsLoading } = usePermissions(open);
    const setRolePermissions = useSetRolePermissions();

    // Draft keyed by role so reopening the modal always reflects server state.
    const [draft, setDraft] = useState<{ roleId: number; ids: number[] } | null>(null);

    const serverSelectedIds = useMemo(
        () => (roleDetail?.permissions ?? []).map((p) => p.id),
        [roleDetail]
    );
    const selectedIds =
        draft && draft.roleId === roleId ? draft.ids : serverSelectedIds;
    const setSelectedIds = (ids: number[]) => {
        if (roleId === null) return;
        setDraft({ roleId, ids });
    };

    const groups = useMemo<PermissionGroup[]>(() => {
        const byResource = new Map<string, PermissionResponse[]>();
        for (const permission of permissions) {
            const bucket = byResource.get(permission.resource) ?? [];
            bucket.push(permission);
            byResource.set(permission.resource, bucket);
        }
        return Array.from(byResource.entries())
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([resource, items]) => ({
                resource,
                permissions: [...items].sort((a, b) => a.action.localeCompare(b.action)),
            }));
    }, [permissions]);

    const handleClose = () => {
        setDraft(null);
        onClose();
    };

    const toggleGroup = (group: PermissionGroup, checked: boolean) => {
        const groupIds = group.permissions.map((p) => p.id);
        setSelectedIds(
            checked
                ? Array.from(new Set([...selectedIds, ...groupIds]))
                : selectedIds.filter((id) => !groupIds.includes(id))
        );
    };

    // Checkbox.Group only reports the IDs of its own resource group, so the
    // selections of every other group must be merged back in explicitly.
    const applyGroupValues = (
        group: PermissionGroup,
        values: Array<string | number | boolean>
    ) => {
        const groupIds = new Set(group.permissions.map((p) => p.id));
        const otherGroupSelections = selectedIds.filter((id) => !groupIds.has(id));
        const nextGroupSelections = values.map(Number);
        setSelectedIds([...otherGroupSelections, ...nextGroupSelections]);
    };

    const handleSave = async () => {
        if (!roleId) return;
        try {
            await setRolePermissions.mutateAsync({ roleId, permissionIds: selectedIds });
            message.success('Cập nhật quyền hạn thành công');
            handleClose();
        } catch (error: unknown) {
            const err = error as { response?: { data?: { message?: string } } };
            message.error(err?.response?.data?.message || 'Không thể cập nhật quyền hạn');
        }
    };

    const isSuperuser = roleDetail?.is_superuser === true;
    const isLoading = roleLoading || permsLoading;
    const isSaving = setRolePermissions.isPending;

    return (
        <Modal
            title={`Quyền hạn: ${(roleName || roleDetail?.name || '').toUpperCase()}`}
            open={open}
            onCancel={handleClose}
            width={screens.md ? 760 : '95%'}
            centered
            destroyOnHidden
            footer={[
                <Button key="cancel" onClick={handleClose} disabled={isSaving}>
                    Hủy
                </Button>,
                <Button
                    key="save"
                    type="primary"
                    icon={<SaveOutlined />}
                    loading={isSaving}
                    disabled={isSuperuser || isLoading}
                    onClick={handleSave}
                >
                    Lưu thay đổi
                </Button>,
            ]}
            styles={{
                body: {
                    maxHeight: '70vh',
                    overflowY: 'auto',
                    padding: screens.md ? '24px' : '12px',
                },
            }}
        >
            <Spin spinning={isLoading}>
                {isSuperuser && (
                    <Alert
                        type="warning"
                        showIcon
                        className="mb-4"
                        message="Vai trò toàn quyền (Superuser)"
                        description="Vai trò này có toàn quyền truy cập mọi chức năng mà không phụ thuộc danh sách quyền bên dưới. Không thể chỉnh sửa quyền hạn."
                    />
                )}

                <div className="flex flex-col gap-4 mt-2">
                    {groups.map((group) => {
                        const groupIds = group.permissions.map((p) => p.id);
                        const checkedCount = groupIds.filter((id) =>
                            selectedIds.includes(id)
                        ).length;
                        const allChecked =
                            groupIds.length > 0 && checkedCount === groupIds.length;
                        const indeterminate =
                            checkedCount > 0 && checkedCount < groupIds.length;

                        return (
                            <div
                                key={group.resource}
                                className="rounded-lg border border-gray-200 p-3"
                            >
                                <div className="flex items-center justify-between mb-2">
                                    <Title level={5} className="m-0 uppercase">
                                        {group.resource}
                                        <Tag className="ml-2">{groupIds.length}</Tag>
                                    </Title>
                                    <Checkbox
                                        checked={allChecked}
                                        indeterminate={indeterminate}
                                        disabled={isSuperuser}
                                        onChange={(e) =>
                                            toggleGroup(group, e.target.checked)
                                        }
                                    >
                                        Chọn tất cả
                                    </Checkbox>
                                </div>
                                <Divider className="!my-2" />
                                <Checkbox.Group
                                    value={
                                        isSuperuser ? groupIds : selectedIds
                                    }
                                    disabled={isSuperuser}
                                    onChange={(values) =>
                                        applyGroupValues(group, values)
                                    }
                                    className="flex flex-col gap-2 w-full"
                                >
                                    {group.permissions.map((permission) => (
                                        <Checkbox
                                            key={permission.id}
                                            value={permission.id}
                                            className="w-full items-start"
                                        >
                                            <div className="flex flex-col ml-2">
                                                <Text strong>{permission.name}</Text>
                                                {permission.description && (
                                                    <Text
                                                        type="secondary"
                                                        className="text-xs"
                                                    >
                                                        {permission.description}
                                                    </Text>
                                                )}
                                            </div>
                                        </Checkbox>
                                    ))}
                                </Checkbox.Group>
                            </div>
                        );
                    })}
                </div>
            </Spin>
        </Modal>
    );
};
