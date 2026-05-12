/**
 * Reusable HTTP client for all backend API calls.
 * Handles:
 * - URL composition with VITE_API_BASE_URL
 * - JSON serialization/deserialization
 * - FormData handling for file uploads
 * - Error normalization
 * - Timeout handling
 */

import { buildApiUrl, config } from '../config';
import { createApiError, NormalizedError } from '../utils/apiError';

export interface FetchOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  headers?: Record<string, string>;
  body?: Record<string, any> | FormData;
  timeout?: number;
  isFormData?: boolean;
}

export class ApiClient {
  private defaultTimeout = 30000; // 30 seconds

  /**
   * Make an HTTP request to the backend.
   */
  async request<T = any>(
    endpoint: string,
    options: FetchOptions = {}
  ): Promise<T> {
    const {
      method = 'GET',
      headers = {},
      body,
      timeout = this.defaultTimeout,
      isFormData = false,
    } = options;

    const url = buildApiUrl(endpoint);

    if (config.isDev) {
      console.debug('[api] request', {
        baseUrl: config.apiBaseUrl,
        endpoint,
        url,
        method,
        timeout,
        isFormData,
        hasEnv: Boolean(import.meta.env.VITE_API_BASE_URL),
      });
    }

    // Build fetch options
    const fetchOpts: RequestInit = {
      method,
      credentials: 'include',
      headers: {
        ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
        ...headers,
      },
    };

    if (body) {
      if (isFormData) {
        fetchOpts.body = body as FormData;
      } else {
        fetchOpts.body = JSON.stringify(body);
      }
    }

    try {
      // Add timeout via AbortController
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), timeout);
      fetchOpts.signal = controller.signal;

      const response = await fetch(url, fetchOpts);
      clearTimeout(timeoutId);

      // Parse response
      let data: any;
      const contentType = response.headers.get('content-type');
      if (contentType?.includes('application/json')) {
        data = await response.json();
      } else {
        data = await response.text();
      }

      // Handle non-200 responses
      if (!response.ok) {
        throw createApiError(
          data?.detail || data?.message || `HTTP ${response.status}`,
          response.status,
          data?.details || data
        );
      }

      return data as T;
    } catch (error: any) {
      // Handle abort/timeout
      if (error.name === 'AbortError') {
        throw createApiError('Request timed out. Please try again.', 408);
      }

      // Re-throw API errors
      if (error.status !== undefined) {
        throw error;
      }

      // Handle network errors
      if (error instanceof TypeError) {
        throw createApiError(
          'Network error. Please check your connection.',
          0
        );
      }

      // Others
      throw createApiError(error?.message || 'Unknown error', undefined, error);
    }
  }

  // Convenience methods
  async get<T = any>(endpoint: string, options?: { timeout?: number }): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET', ...options });
  }

  async post<T = any>(
    endpoint: string,
    body?: any,
    options?: { timeout?: number }
  ): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body,
      isFormData: body instanceof FormData,
      ...options,
    });
  }

  async postFormData<T = any>(
    endpoint: string,
    data: FormData,
    options?: { timeout?: number }
  ): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: data,
      isFormData: true,
      ...options,
    });
  }

  async put<T = any>(
    endpoint: string,
    body?: any,
    options?: { timeout?: number }
  ): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body,
      ...options,
    });
  }

  async delete<T = any>(endpoint: string, options?: { timeout?: number }): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE', ...options });
  }
}

// Singleton instance
export const apiClient = new ApiClient();
