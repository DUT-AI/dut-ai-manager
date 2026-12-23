import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  RoleResponse,
  RoleCreate,
  RoleUpdate,
  RolePermissionsUpdate,
  PermissionResponse,
  UserRolesResponse,
  UserRolesUpdate
} from '@/features/rbac/types/rbac.types';

export const rbacService = {
  // Roles
  getRoles: async (): Promise<ApiResponse<RoleResponse[]>> => {
    const response = await axiosInstance.get<ApiResponse<RoleResponse[]>>('/rbac/roles');
    return response.data;
  },

  getRoleById: async (id: number): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.get<ApiResponse<RoleResponse>>(`/rbac/roles/${id}`);
    return response.data;
  },

  createRole: async (data: RoleCreate): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.post<ApiResponse<RoleResponse>>('/rbac/roles', data);
    return response.data;
  },

  updateRole: async (id: number, data: RoleUpdate): Promise<ApiResponse<RoleResponse>> => {
    const response = await axiosInstance.put<ApiResponse<RoleResponse>>(`/rbac/roles/${id}`, data);
    return response.data;
  },

  deleteRole: async (id: number): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/rbac/roles/${id}`);
    return response.data;
  },

  // Permission catalog (read-only, code-first SSOT synced into DB at startup)
  getPermissions: async (): Promise<ApiResponse<PermissionResponse[]>> => {
    const response = await axiosInstance.get<ApiResponse<PermissionResponse[]>>('/rbac/permissions');
    return response.data;
  },

  // Role-Permission assignment (atomic bulk replace)
  setRolePermissions: async (
    roleId: number,
    permissionIds: number[]
  ): Promise<ApiResponse<RoleResponse>> => {
    const payload: RolePermissionsUpdate = { permission_ids: permissionIds };
    const response = await axiosInstance.put<ApiResponse<RoleResponse>>(
      `/rbac/roles/${roleId}/permissions`,
      payload
    );
    return response.data;
  },

  getUserRoles: async (userId: number): Promise<ApiResponse<UserRolesResponse>> => {
    const response = await axiosInstance.get<ApiResponse<UserRolesResponse>>(`/rbac/users/${userId}/roles`);
    return response.data;
  },

  setUserRoles: async (userId: number, roleIds: number[]): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.put<ApiResponse<boolean>>(
      `/rbac/users/${userId}/roles`,
      { role_ids: roleIds } satisfies UserRolesUpdate
    );
    return response.data;
  },
};
