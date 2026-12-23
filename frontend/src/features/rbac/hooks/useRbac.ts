import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { rbacService } from '@/features/rbac/services/rbac.service';
import type { RoleCreate, RoleUpdate } from '@/features/rbac/types/rbac.types';

// Query Keys
const rbacKeys = {
  roles: ['roles'] as const,
  role: (id: number) => ['roles', id] as const,
  permissions: ['permissions'] as const,
};

// Queries
export const useRoles = () => {
  return useQuery({
    queryKey: rbacKeys.roles,
    queryFn: async () => {
      const response = await rbacService.getRoles();
      return response.data ?? [];
    },
    staleTime: 10 * 60 * 1000, // 10 minutes - rarely changes
  });
};

export const useRole = (roleId: number | null, enabled: boolean = true) => {
  return useQuery({
    queryKey: roleId ? rbacKeys.role(roleId) : ['roles', 'detail'],
    queryFn: async () => {
      if (!roleId) return null;
      const response = await rbacService.getRoleById(roleId);
      return response.data ?? null;
    },
    enabled: enabled && !!roleId,
  });
};

export const usePermissions = (enabled: boolean = true) => {
  return useQuery({
    queryKey: rbacKeys.permissions,
    queryFn: async () => {
      const response = await rbacService.getPermissions();
      return response.data ?? [];
    },
    enabled,
    staleTime: 10 * 60 * 1000, // 10 minutes - rarely changes
  });
};

// Role Mutations
export const useCreateRole = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: RoleCreate) => rbacService.createRole(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: rbacKeys.roles });
    },
  });
};

export const useUpdateRole = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: RoleUpdate }) =>
      rbacService.updateRole(id, data),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: rbacKeys.roles });
      queryClient.invalidateQueries({ queryKey: rbacKeys.role(variables.id) });
    },
  });
};

export const useDeleteRole = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => rbacService.deleteRole(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: rbacKeys.roles });
    },
  });
};

// Role-Permission assignment (atomic bulk replace)
export const useSetRolePermissions = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ roleId, permissionIds }: { roleId: number; permissionIds: number[] }) =>
      rbacService.setRolePermissions(roleId, permissionIds),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: rbacKeys.roles });
      queryClient.invalidateQueries({ queryKey: rbacKeys.role(variables.roleId) });
    },
  });
};
