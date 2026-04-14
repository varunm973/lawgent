/**
 * LawGent API Client Configuration
 * Production-ready API integration with security features
 */

// API Configuration
const API_CONFIG = {
  baseUrl: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000',
  timeout: 30000,
  retries: 3,
};

// Token storage keys
const TOKEN_KEYS = {
  access: 'lawgent_access_token',
  refresh: 'lawgent_refresh_token',
  user: 'lawgent_user',
};

/**
 * Securely store tokens
 */
export function setTokens(accessToken: string, refreshToken?: string): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem(TOKEN_KEYS.access, accessToken);
    if (refreshToken) {
      localStorage.setItem(TOKEN_KEYS.refresh, refreshToken);
    }
  }
}

/**
 * Get stored access token
 */
export function getAccessToken(): string | null {
  if (typeof window !== 'undefined') {
    return localStorage.getItem(TOKEN_KEYS.access);
  }
  return null;
}

/**
 * Get stored refresh token
 */
export function getRefreshToken(): string | null {
  if (typeof window !== 'undefined') {
    return localStorage.getItem(TOKEN_KEYS.refresh);
  }
  return null;
}

/**
 * Clear all tokens (logout)
 */
export function clearTokens(): void {
  if (typeof window !== 'undefined') {
    localStorage.removeItem(TOKEN_KEYS.access);
    localStorage.removeItem(TOKEN_KEYS.refresh);
    localStorage.removeItem(TOKEN_KEYS.user);
  }
}

/**
 * Store user data
 */
export function setUser(user: any): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem(TOKEN_KEYS.user, JSON.stringify(user));
  }
}

/**
 * Get stored user data
 */
export function getUser(): any | null {
  if (typeof window !== 'undefined') {
    const user = localStorage.getItem(TOKEN_KEYS.user);
    return user ? JSON.parse(user) : null;
  }
  return null;
}

/**
 * Check if user is authenticated
 */
export function isAuthenticated(): boolean {
  return !!getAccessToken();
}

// API Error class
export class APIError extends Error {
  status: number;
  data: any;

  constructor(message: string, status: number, data?: any) {
    super(message);
    this.name = 'APIError';
    this.status = status;
    this.data = data;
  }
}

/**
 * Refresh the access token
 */
async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return null;

  try {
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/auth/refresh`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });

    if (response.ok) {
      const data = await response.json();
      setTokens(data.access_token, data.refresh_token);
      return data.access_token;
    }
  } catch (error) {
    console.error('Token refresh failed:', error);
  }

  clearTokens();
  return null;
}

/**
 * Main API request function with auth handling
 */
export async function apiRequest<T = any>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_CONFIG.baseUrl}${endpoint}`;
  
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  // Add auth token if available
  const token = getAccessToken();
  if (token) {
    (headers as Record<string, string>)['Authorization'] = `Bearer ${token}`;
  }

  let response = await fetch(url, {
    ...options,
    headers,
  });

  // Handle 401 - try to refresh token
  if (response.status === 401 && token) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      (headers as Record<string, string>)['Authorization'] = `Bearer ${newToken}`;
      response = await fetch(url, {
        ...options,
        headers,
      });
    } else {
      // Redirect to login
      if (typeof window !== 'undefined') {
        window.location.href = '/login';
      }
      throw new APIError('Session expired', 401);
    }
  }

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new APIError(
      errorData.detail || `Request failed with status ${response.status}`,
      response.status,
      errorData
    );
  }

  return response.json();
}

// ==================== Auth API ====================
export const authAPI = {
  login: async (email: string, password: string) => {
    // Backend expects form data, not JSON
    const formData = new URLSearchParams();
    formData.append('username', email);
    formData.append('password', password);
    
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: formData.toString(),
    });

    if (!response.ok) {
      let errorMessage = 'Login failed';
      try {
        const error = await response.json();
        errorMessage = typeof error.detail === 'string' 
          ? error.detail 
          : (error.message || 'Invalid credentials');
      } catch {
        errorMessage = `Login failed (${response.status})`;
      }
      throw new Error(errorMessage);
    }

    const data = await response.json();
    setTokens(data.access_token, data.refresh_token);
    if (data.user) {
      setUser(data.user);
    }
    return data;
  },

  register: async (userData: {
    email: string;
    password: string;
    first_name: string;
    last_name: string;
    organization_name?: string;
    phone?: string;
  }) => {
    // Backend expects: email, password, full_name, firm_name
    const backendData = {
      email: userData.email,
      password: userData.password,
      full_name: `${userData.first_name} ${userData.last_name}`.trim(),
      firm_name: userData.organization_name || null
    };
    
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/auth/register`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(backendData),
    });

    if (!response.ok) {
      let errorMessage = 'Registration failed';
      try {
        const error = await response.json();
        if (typeof error.detail === 'string') {
          errorMessage = error.detail;
        } else if (Array.isArray(error.detail)) {
          errorMessage = error.detail.map((e: any) => e.msg || e.message || String(e)).join(', ');
        }
      } catch {
        errorMessage = `Registration failed (${response.status})`;
      }
      throw new Error(errorMessage);
    }

    return response.json();
  },

  logout: async () => {
    try {
      await apiRequest('/api/v1/auth/logout', { method: 'POST' });
    } finally {
      clearTokens();
    }
  },

  getCurrentUser: () => apiRequest('/api/v1/auth/me'),

  changePassword: (currentPassword: string, newPassword: string) =>
    apiRequest('/api/v1/auth/password/change', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),

  setupMFA: () => apiRequest('/api/v1/auth/mfa/setup', { method: 'POST' }),

  verifyMFA: (code: string) =>
    apiRequest('/api/v1/auth/mfa/verify', {
      method: 'POST',
      body: JSON.stringify({ code }),
    }),
};

// ==================== AI Research API ====================
export const aiAPI = {
  research: async (question: string, queryType?: string, context?: string) => {
    return apiRequest('/api/v1/ai/research', {
      method: 'POST',
      body: JSON.stringify({
        question,
        query_type: queryType || 'general_research',
        context,
      }),
    });
  },

  researchStream: async function* (question: string, queryType?: string) {
    const token = getAccessToken();
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/ai/research/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
      },
      body: JSON.stringify({ question, query_type: queryType, stream: true }),
    });

    const reader = response.body?.getReader();
    if (!reader) return;

    const decoder = new TextDecoder();
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield decoder.decode(value);
    }
  },

  analyzeContract: (contractText: string, analysisType: 'comprehensive' | 'risks' | 'compliance' = 'comprehensive') =>
    apiRequest('/api/v1/ai/contract/analyze', {
      method: 'POST',
      body: JSON.stringify({ contract_text: contractText, analysis_type: analysisType }),
    }),

  searchCases: (query: string, court?: string, limit: number = 10) =>
    apiRequest('/api/v1/ai/search/cases', {
      method: 'POST',
      body: JSON.stringify({ query, court, limit }),
    }),

  searchStatutes: (query: string, actTitle?: string, limit: number = 10) =>
    apiRequest('/api/v1/ai/search/statutes', {
      method: 'POST',
      body: JSON.stringify({ query, act_title: actTitle, limit }),
    }),

  getContractActSection: (sectionNumber: number) =>
    apiRequest(`/api/v1/ai/contract-act/section/${sectionNumber}`),

  queryContractAct: (question: string) =>
    apiRequest('/api/v1/ai/contract-act/query', {
      method: 'POST',
      body: JSON.stringify({ question }),
    }),

  health: () => apiRequest('/api/v1/ai/health'),
};

// ==================== Documents API ====================
export const documentsAPI = {
  list: (params?: { case_id?: string; document_type?: string; search?: string; limit?: number; offset?: number }) => {
    const queryParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) queryParams.append(key, String(value));
      });
    }
    const query = queryParams.toString();
    return apiRequest(`/api/v1/documents/${query ? `?${query}` : ''}`);
  },

  get: (documentId: string) => apiRequest(`/api/v1/documents/${documentId}`),

  upload: async (file: File, metadata: { name: string; description?: string; document_type: string; case_id?: string }) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('name', metadata.name);
    if (metadata.description) formData.append('description', metadata.description);
    formData.append('document_type', metadata.document_type);
    if (metadata.case_id) formData.append('case_id', metadata.case_id);

    const token = getAccessToken();
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/documents/`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new APIError(error.detail || 'Upload failed', response.status);
    }

    return response.json();
  },

  update: (documentId: string, data: { name?: string; description?: string; tags?: string[] }) =>
    apiRequest(`/api/v1/documents/${documentId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  delete: (documentId: string) =>
    apiRequest(`/api/v1/documents/${documentId}`, { method: 'DELETE' }),

  getVersions: (documentId: string) =>
    apiRequest(`/api/v1/documents/${documentId}/versions`),

  addAnnotation: (documentId: string, annotation: { annotation_type: string; content: string; page_number?: number; selected_text?: string }) =>
    apiRequest(`/api/v1/documents/${documentId}/annotations`, {
      method: 'POST',
      body: JSON.stringify(annotation),
    }),

  getAnnotations: (documentId: string) =>
    apiRequest(`/api/v1/documents/${documentId}/annotations`),
};

// ==================== Case Chats API ====================
export const caseChatAPI = {
  // Case Chat CRUD
  list: (params?: { status?: string; case_type?: string; search?: string; limit?: number; offset?: number }) => {
    const queryParams = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) queryParams.append(key, String(value));
      });
    }
    const query = queryParams.toString();
    return apiRequest(`/api/v1/case-chats${query ? `?${query}` : ''}`);
  },

  get: (chatId: string) => apiRequest(`/api/v1/case-chats/${chatId}`),

  create: (data: {
    title: string;
    case_number?: string;
    court_case_number?: string;
    case_type?: string;
    court_type?: string;
    court_name?: string;
    client_name?: string;
    opposite_party?: string;
    filing_date?: string;
    next_hearing_date?: string;
    tags?: string[];
  }) => apiRequest('/api/v1/case-chats', {
    method: 'POST',
    body: JSON.stringify(data),
  }),

  update: (chatId: string, data: {
    title?: string;
    case_number?: string;
    court_case_number?: string;
    case_type?: string;
    court_type?: string;
    court_name?: string;
    client_name?: string;
    opposite_party?: string;
    status?: string;
    filing_date?: string;
    next_hearing_date?: string;
    tags?: string[];
  }) => apiRequest(`/api/v1/case-chats/${chatId}`, {
    method: 'PATCH',
    body: JSON.stringify(data),
  }),

  // Messages
  getMessages: (chatId: string, limit?: number, offset?: number) => {
    const params = new URLSearchParams();
    if (limit) params.append('limit', String(limit));
    if (offset) params.append('offset', String(offset));
    return apiRequest(`/api/v1/case-chats/${chatId}/messages?${params}`);
  },

  sendMessage: (chatId: string, content: string, messageType?: string) =>
    apiRequest(`/api/v1/case-chats/${chatId}/messages`, {
      method: 'POST',
      body: JSON.stringify({ content, message_type: messageType || 'text' }),
    }),

  // Documents
  getDocuments: (chatId: string) =>
    apiRequest(`/api/v1/case-chats/${chatId}/documents`),

  uploadDocument: async (chatId: string, file: File, documentType?: string, documentDate?: string) => {
    const formData = new FormData();
    formData.append('file', file);
    if (documentType) formData.append('document_type', documentType);
    if (documentDate) formData.append('document_date', documentDate);

    const token = getAccessToken();
    const response = await fetch(`${API_CONFIG.baseUrl}/api/v1/case-chats/${chatId}/documents`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
      },
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new APIError(error.detail || 'Upload failed', response.status);
    }

    return response.json();
  },

  // Strategy & Analysis
  generateStrategy: (chatId: string, includeAllDocuments?: boolean, focusAreas?: string[]) =>
    apiRequest(`/api/v1/case-chats/${chatId}/strategy`, {
      method: 'POST',
      body: JSON.stringify({ 
        include_all_documents: includeAllDocuments ?? true,
        focus_areas: focusAreas 
      }),
    }),

  handleCriticalSituation: (chatId: string, situation: string) =>
    apiRequest(`/api/v1/case-chats/${chatId}/critical-situation`, {
      method: 'POST',
      body: JSON.stringify({ situation }),
    }),

  // Activities
  getActivities: (chatId: string, limit?: number, offset?: number) => {
    const params = new URLSearchParams();
    if (limit) params.append('limit', String(limit));
    if (offset) params.append('offset', String(offset));
    return apiRequest(`/api/v1/case-chats/${chatId}/activities?${params}`);
  },
};

// ==================== Health API ====================
export const healthAPI = {
  check: async () => {
    const response = await fetch(`${API_CONFIG.baseUrl}/health`);
    return response.json();
  },
};

// Default export
const api = {
  auth: authAPI,
  ai: aiAPI,
  documents: documentsAPI,
  caseChats: caseChatAPI,
  health: healthAPI,
  request: apiRequest,
};

export default api;
