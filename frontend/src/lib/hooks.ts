import { useQuery } from '@tanstack/react-query'
import { api } from './api'

export const useCategories = () =>
  useQuery({
    queryKey: ['categories'],
    queryFn: () => api<any>('/categories/', { params: { page_size: 200 } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })

export const useTeams = () =>
  useQuery({
    queryKey: ['teams'],
    queryFn: () => api<any>('/teams/', { params: { page_size: 100 } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })

export const useAgents = () =>
  useQuery({
    queryKey: ['users-agents'],
    queryFn: () => api<any>('/users/agents/'),
    staleTime: 60000,
  })

export const useUsersList = () =>
  useQuery({
    queryKey: ['users-list'],
    queryFn: () => api<any>('/users/', { params: { page_size: 200 } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })

export const useDepartments = () =>
  useQuery({
    queryKey: ['departments'],
    queryFn: () => api<any>('/departments/', { params: { page_size: 100 } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })

export const useServices = (params: Record<string, any> = {}) =>
  useQuery({
    queryKey: ['services', params],
    queryFn: () => api<any>('/catalog/services/', { params: { page_size: 200, ...params } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })

export const useServiceCategories = () =>
  useQuery({
    queryKey: ['service-categories'],
    queryFn: () => api<any>('/catalog/categories/', { params: { page_size: 200 } }),
    select: (d) => d.results || d,
    staleTime: 60000,
  })
