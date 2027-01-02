package com.exammate.app.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.exammate.app.data.local.TokenStore
import com.exammate.app.data.model.*
import com.exammate.app.data.remote.ApiClient
import com.exammate.app.data.remote.extractError
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isCheckingSession: Boolean = true,
    val isLoading: Boolean = false,
    val user: UserDto? = null,
    val error: String? = null,
    val universities: List<UniversityDto> = emptyList(),
    val courses: List<CourseDto> = emptyList(),
    val semesters: List<SemesterDto> = emptyList(),
    val apiBaseUrl: String = ""
)

class AuthViewModel(
    private val tokenStore: TokenStore,
    private val apiClient: ApiClient
) : ViewModel() {

    private val _state = MutableStateFlow(AuthUiState(apiBaseUrl = tokenStore.getApiBaseUrl()))
    val state: StateFlow<AuthUiState> = _state.asStateFlow()

    init {
        restoreSession()
        loadUniversities()
    }

    fun restoreSession() {
        val access = tokenStore.getAccessToken()
        if (access.isNullOrBlank()) {
            _state.update { it.copy(isCheckingSession = false, user = null) }
            return
        }
        viewModelScope.launch {
            _state.update { it.copy(isCheckingSession = true, error = null) }
            try {
                val res = apiClient.api().getProfile()
                if (res.isSuccessful) {
                    _state.update { it.copy(isCheckingSession = false, user = res.body()) }
                } else {
                    tokenStore.clearTokens()
                    _state.update { it.copy(isCheckingSession = false, user = null) }
                }
            } catch (_: Exception) {
                _state.update { it.copy(isCheckingSession = false, user = null) }
            }
        }
    }

    fun login(email: String, password: String) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            try {
                val res = apiClient.api().login(LoginRequest(email.trim(), password))
                if (res.isSuccessful && res.body() != null) {
                    val auth = res.body()!!
                    tokenStore.saveTokens(auth.access, auth.refresh)
                    _state.update { it.copy(isLoading = false, user = auth.user) }
                } else {
                    _state.update {
                        it.copy(isLoading = false, error = res.extractError("Invalid email or password"))
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isLoading = false, error = e.localizedMessage ?: "Network error")
                }
            }
        }
    }

    fun register(
        fullName: String,
        email: String,
        password: String,
        universityId: String?,
        courseId: String?,
        semesterId: String?,
        enrollmentId: String,
        dpdpAccepted: Boolean,
        adultAttested: Boolean
    ) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            try {
                val res = apiClient.api().register(
                    RegisterRequest(
                        email = email.trim(),
                        fullName = fullName.trim(),
                        password = password,
                        university = universityId,
                        course = courseId,
                        currentSemester = semesterId,
                        enrollmentId = enrollmentId.trim(),
                        dpdpConsentAccepted = dpdpAccepted,
                        isAdultAttested = adultAttested
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    val auth = res.body()!!
                    tokenStore.saveTokens(auth.access, auth.refresh)
                    _state.update { it.copy(isLoading = false, user = auth.user) }
                } else {
                    _state.update {
                        it.copy(isLoading = false, error = res.extractError("Registration failed"))
                    }
                }
            } catch (e: Exception) {
                _state.update {
                    it.copy(isLoading = false, error = e.localizedMessage ?: "Network error")
                }
            }
        }
    }

    fun loadUniversities() {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getUniversities()
                if (res.isSuccessful) {
                    _state.update { it.copy(universities = res.body()?.results.orEmpty()) }
                }
            } catch (_: Exception) {}
        }
    }

    fun loadCourses(universityId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getCourses(universityId)
                if (res.isSuccessful) {
                    _state.update { it.copy(courses = res.body()?.results.orEmpty(), semesters = emptyList()) }
                }
            } catch (_: Exception) {}
        }
    }

    fun loadSemesters(courseId: String) {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getSemesters(courseId)
                if (res.isSuccessful) {
                    _state.update { it.copy(semesters = res.body()?.results.orEmpty()) }
                }
            } catch (_: Exception) {}
        }
    }

    fun updateApiBaseUrl(newUrl: String) {
        tokenStore.setApiBaseUrl(newUrl)
        apiClient.invalidate()
        _state.update { it.copy(apiBaseUrl = tokenStore.getApiBaseUrl(), error = null) }
        loadUniversities()
    }

    fun logout() {
        viewModelScope.launch {
            val refresh = tokenStore.getRefreshToken()
            if (!refresh.isNullOrBlank()) {
                try {
                    apiClient.api().logout(LogoutRequest(refresh))
                } catch (_: Exception) {}
            }
            tokenStore.clearTokens()
            _state.update { it.copy(user = null, error = null) }
        }
    }

    fun updateProfile(
        fullName: String,
        universityId: String?,
        courseId: String?,
        semesterId: String?,
        enrollmentId: String
    ) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            try {
                val res = apiClient.api().updateProfile(
                    UpdateProfileRequest(
                        fullName = fullName.trim().ifBlank { null },
                        university = universityId,
                        course = courseId,
                        currentSemester = semesterId,
                        enrollmentId = enrollmentId.trim()
                    )
                )
                if (res.isSuccessful && res.body() != null) {
                    _state.update { it.copy(isLoading = false, user = res.body()) }
                } else {
                    _state.update { it.copy(isLoading = false, error = res.extractError("Profile update failed")) }
                }
            } catch (e: Exception) {
                _state.update { it.copy(isLoading = false, error = e.localizedMessage) }
            }
        }
    }

    fun refreshProfile() {
        viewModelScope.launch {
            try {
                val res = apiClient.api().getProfile()
                if (res.isSuccessful) {
                    _state.update { it.copy(user = res.body()) }
                }
            } catch (_: Exception) {}
        }
    }

    fun deleteAccount(password: String, onError: (String) -> Unit) {
        viewModelScope.launch {
            _state.update { it.copy(isLoading = true, error = null) }
            try {
                val res = apiClient.api().deleteAccount(DeleteAccountRequest(password))
                if (res.isSuccessful) {
                    tokenStore.clearTokens()
                    _state.update { it.copy(isLoading = false, user = null, error = null) }
                } else {
                    val msg = res.extractError("Could not delete account")
                    _state.update { it.copy(isLoading = false) }
                    onError(msg)
                }
            } catch (e: Exception) {
                _state.update { it.copy(isLoading = false) }
                onError(e.localizedMessage ?: "Network error")
            }
        }
    }

    fun clearError() {
        _state.update { it.copy(error = null) }
    }
}
