import type { Schema } from '@/types/api';

export const RolePermission = {
  CREATE: 'role:create',
  READ: 'role:read',
  UPDATE: 'role:update',
  DELETE: 'role:delete',
} as const;

export const UserPermission = {
  CREATE: 'user:create',
  READ: 'user:read',
  UPDATE: 'user:update',
  DELETE: 'user:delete',
} as const;

export const BonusPointPermission = {
  CREATE: 'bonus_point:create',
  READ: 'bonus_point:read',
  UPDATE: 'bonus_point:update',
  DELETE: 'bonus_point:delete',
  READ_ALL: 'bonus_point:read_all',
} as const;

export const ViolationPermission = {
  CREATE: 'violation:create',
  READ: 'violation:read',
  UPDATE: 'violation:update',
  DELETE: 'violation:delete',
  READ_ALL: 'violation:read_all',
} as const;

export const PermissionRequestPermission = {
  CREATE: 'permission_request:create',
  READ: 'permission_request:read',
  UPDATE: 'permission_request:update',
  DELETE: 'permission_request:delete',
  READ_ALL: 'permission_request:read_all',
  MANAGE: 'permission_request:manage',
} as const;

export const TeamPermission = {
  CREATE: 'team:create',
  READ: 'team:read',
  UPDATE: 'team:update',
  DELETE: 'team:delete',
} as const;

export const TeamMemberPermission = {
  CREATE: 'team_member:create',
  READ: 'team_member:read',
  UPDATE: 'team_member:update',
  DELETE: 'team_member:delete',
} as const;

export const HomeworkPermission = {
  CREATE: 'homework:create',
  READ: 'homework:read',
  UPDATE: 'homework:update',
  DELETE: 'homework:delete',
} as const;

export const HomeworkSubmissionPermission = {
  CREATE: 'homework_submission:create',
  READ: 'homework_submission:read',
  UPDATE: 'homework_submission:update',
  DELETE: 'homework_submission:delete',
} as const;

export const BillingPermission = {
  CREATE: 'billing:create',
  READ: 'billing:read',
  UPDATE: 'billing:update',
  MY_INVOICES: 'billing:my_invoices',
  DELETE: 'billing:delete',
} as const;

export const ReportPermission = {
  READ_ALL: 'report:read_all',
} as const;

export type PermissionResponse = Schema<'PermissionResponse'>;
export type RoleResponse = Schema<'RoleResponse'>;

export type RoleCreate = Schema<'RoleCreate'>;
export type RoleUpdate = Schema<'RoleUpdate'>;
export type RolePermissionsUpdate = Schema<'RolePermissionsUpdate'>;

export type UserRolesResponse = Schema<'UserRolesResponse'>;
export type UserRolesUpdate = Schema<'UserRolesUpdate'>;
