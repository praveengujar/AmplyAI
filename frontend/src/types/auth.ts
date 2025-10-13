export interface User {
  id: string
  email: string
  first_name: string
  last_name: string
  is_active: boolean
  is_verified: boolean
  created_at: string
  updated_at: string
  profile?: UserProfile
}

export interface UserProfile {
  company_name?: string
  phone_number?: string
  timezone?: string
  avatar_url?: string
}

export interface LoginCredentials {
  email: string
  password: string
}

export interface RegisterData {
  email: string
  password: string
  confirm_password: string
  first_name: string
  last_name: string
  company_name?: string
  terms_accepted: boolean
}

export interface AuthResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: User
}

export interface PasswordResetRequest {
  email: string
}

export interface PasswordReset {
  token: string
  new_password: string
  confirm_password: string
}

export interface ChangePassword {
  current_password: string
  new_password: string
  confirm_password: string
}