'use client'

import React, { createContext, useContext, useReducer, useEffect, ReactNode } from 'react'
import { useRouter } from 'next/navigation'
import Cookies from 'js-cookie'
import { authApi } from '@/lib/api/auth'
import { User, LoginCredentials, RegisterData } from '@/types/auth'

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
}

type AuthAction =
  | { type: 'AUTH_START' }
  | { type: 'AUTH_SUCCESS'; payload: User }
  | { type: 'AUTH_ERROR'; payload: string }
  | { type: 'AUTH_LOGOUT' }
  | { type: 'CLEAR_ERROR' }

interface AuthContextType extends AuthState {
  login: (credentials: LoginCredentials) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => void
  clearError: () => void
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

const authReducer = (state: AuthState, action: AuthAction): AuthState => {
  switch (action.type) {
    case 'AUTH_START':
      return {
        ...state,
        isLoading: true,
        error: null,
      }
    case 'AUTH_SUCCESS':
      return {
        ...state,
        user: action.payload,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      }
    case 'AUTH_ERROR':
      return {
        ...state,
        user: null,
        isAuthenticated: false,
        isLoading: false,
        error: action.payload,
      }
    case 'AUTH_LOGOUT':
      return {
        ...state,
        user: null,
        isAuthenticated: false,
        isLoading: false,
        error: null,
      }
    case 'CLEAR_ERROR':
      return {
        ...state,
        error: null,
      }
    default:
      return state
  }
}

const initialState: AuthState = {
  user: null,
  isAuthenticated: false,
  isLoading: true,
  error: null,
}

interface AuthProviderProps {
  children: ReactNode
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [state, dispatch] = useReducer(authReducer, initialState)
  const router = useRouter()

  // Check for existing token on app load
  useEffect(() => {
    const initializeAuth = async () => {
      const token = Cookies.get('auth_token')

      if (token) {
        try {
          dispatch({ type: 'AUTH_START' })
          const user = await authApi.getCurrentUser()
          dispatch({ type: 'AUTH_SUCCESS', payload: user })
        } catch (error) {
          console.error('Token validation failed:', error)
          Cookies.remove('auth_token')
          dispatch({ type: 'AUTH_ERROR', payload: 'Session expired' })
        }
      } else {
        dispatch({ type: 'AUTH_LOGOUT' })
      }
    }

    initializeAuth()
  }, [])

  const login = async (credentials: LoginCredentials) => {
    try {
      dispatch({ type: 'AUTH_START' })

      const response = await authApi.login(credentials)

      // Store token in secure cookie
      Cookies.set('auth_token', response.access_token, {
        expires: 30, // 30 days
        secure: process.env.NODE_ENV === 'production',
        sameSite: 'strict',
      })

      dispatch({ type: 'AUTH_SUCCESS', payload: response.user })

      // Redirect to dashboard
      router.push('/dashboard')
    } catch (error: any) {
      const errorMessage = error?.response?.data?.detail || 'Login failed'
      dispatch({ type: 'AUTH_ERROR', payload: errorMessage })
    }
  }

  const register = async (data: RegisterData) => {
    try {
      dispatch({ type: 'AUTH_START' })

      const response = await authApi.register(data)

      // Store token in secure cookie
      Cookies.set('auth_token', response.access_token, {
        expires: 30, // 30 days
        secure: process.env.NODE_ENV === 'production',
        sameSite: 'strict',
      })

      dispatch({ type: 'AUTH_SUCCESS', payload: response.user })

      // Redirect to onboarding
      router.push('/onboarding')
    } catch (error: any) {
      const errorMessage = error?.response?.data?.detail || 'Registration failed'
      dispatch({ type: 'AUTH_ERROR', payload: errorMessage })
    }
  }

  const logout = () => {
    Cookies.remove('auth_token')
    dispatch({ type: 'AUTH_LOGOUT' })
    router.push('/login')
  }

  const clearError = () => {
    dispatch({ type: 'CLEAR_ERROR' })
  }

  const value: AuthContextType = {
    ...state,
    login,
    register,
    logout,
    clearError,
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}