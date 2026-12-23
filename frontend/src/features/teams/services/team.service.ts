import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type { TeamOptionDto, TeamResponse, TeamCreate, TeamUpdate } from '@/features/teams/types/team.types';

export const teamService = {
  subPath: 'teams',

  async getTeams(page = 1, pageSize = 100) {
    const response = await axiosInstance.get<ApiResponse<TeamResponse[]>>(`/${this.subPath}`, {
      params: { page: Math.max(1, page), page_size: pageSize }
    });
    return response.data;
  },

  async getTeamOptions() {
    const response = await axiosInstance.get<ApiResponse<TeamOptionDto[]>>(`/${this.subPath}/options`);
    return response.data;
  },

  async getTeam(id: number) {
    const response = await axiosInstance.get<ApiResponse<TeamResponse>>(`/${this.subPath}/${id}`);
    return response.data;
  },

  async createTeam(data: TeamCreate) {
    const response = await axiosInstance.post<ApiResponse<TeamResponse>>(`/${this.subPath}`, data);
    return response.data;
  },

  async updateTeam(id: number, data: TeamUpdate) {
    const response = await axiosInstance.put<ApiResponse<TeamResponse>>(`/${this.subPath}/${id}`, data);
    return response.data;
  },

  async deleteTeam(id: number) {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/${this.subPath}/${id}`);
    return response.data;
  }
};
