import { ApiError, request } from './client'

export interface RegisterInput {
  firstName: string
  lastName: string
  username: string
  email: string
  password: string
}

export interface UserOut {
  id: number
  first_name: string
  last_name: string
  username: string
  email: string
  created_at: string
}

export function register(input: RegisterInput): Promise<UserOut> {
  return request<UserOut>('/users/register', {
    method: 'POST',
    body: {
      first_name: input.firstName,
      last_name: input.lastName,
      username: input.username,
      email: input.email,
      hashed_password: input.password,
      created_at: new Date().toISOString(),
    },
  })
}

export async function login(username: string, password: string): Promise<string> {
  const res = await request<{ access_token?: string; error?: string }>('/users/login', {
    method: 'POST',
    body: { username, password },
  })
  if (!res.access_token) throw new ApiError(res.error ?? 'Invalid username or password', 401)
  return res.access_token
}
