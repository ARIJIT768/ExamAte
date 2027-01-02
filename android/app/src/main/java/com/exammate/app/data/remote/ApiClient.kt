package com.exammate.app.data.remote

import com.exammate.app.data.local.TokenStore
import com.exammate.app.data.model.RefreshRequest
import com.jakewharton.retrofit2.converter.kotlinx.serialization.asConverterFactory
import kotlinx.serialization.json.Json
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import java.util.concurrent.TimeUnit

class ApiClient(private val tokenStore: TokenStore) {

    val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        coerceInputValues = true
    }

    @Volatile
    private var cachedBaseUrl: String? = null

    @Volatile
    private var cachedApi: ExamMateApi? = null

    fun api(): ExamMateApi {
        val currentBase = tokenStore.getApiBaseUrl()
        val existing = cachedApi
        if (existing != null && cachedBaseUrl == currentBase) {
            return existing
        }
        synchronized(this) {
            val recheckBase = tokenStore.getApiBaseUrl()
            if (cachedApi != null && cachedBaseUrl == recheckBase) {
                return cachedApi!!
            }
            val built = buildRetrofit(recheckBase).create(ExamMateApi::class.java)
            cachedBaseUrl = recheckBase
            cachedApi = built
            return built
        }
    }

    fun invalidate() {
        cachedApi = null
        cachedBaseUrl = null
    }

    private fun buildRetrofit(baseUrl: String): Retrofit {
        val logging = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }

        val authInterceptor = Interceptor { chain ->
            val original = chain.request()
            val token = tokenStore.getAccessToken()
            val req = if (!token.isNullOrBlank() && !original.url.encodedPath.contains("auth/login") &&
                !original.url.encodedPath.contains("auth/register") &&
                !original.url.encodedPath.contains("auth/refresh")
            ) {
                original.newBuilder()
                    .header("Authorization", "Bearer $token")
                    .build()
            } else {
                original
            }
            chain.proceed(req)
        }

        val tokenAuthenticator = object : Authenticator {
            override fun authenticate(route: Route?, response: Response): Request? {
                if (responseCount(response) >= 2) return null
                val refreshToken = tokenStore.getRefreshToken() ?: return null

                synchronized(this@ApiClient) {
                    val currentAccess = tokenStore.getAccessToken()
                    val requestAccess = response.request.header("Authorization")?.removePrefix("Bearer ")
                    if (!currentAccess.isNullOrBlank() && currentAccess != requestAccess) {
                        return response.request.newBuilder()
                            .header("Authorization", "Bearer $currentAccess")
                            .build()
                    }

                    val refreshClient = OkHttpClient.Builder()
                        .connectTimeout(15, TimeUnit.SECONDS)
                        .readTimeout(15, TimeUnit.SECONDS)
                        .build()

                    val refreshRetrofit = Retrofit.Builder()
                        .baseUrl(baseUrl)
                        .client(refreshClient)
                        .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
                        .build()
                        .create(ExamMateApi::class.java)

                    val callResult = kotlinx.coroutines.runBlocking {
                        try {
                            refreshRetrofit.refresh(RefreshRequest(refreshToken))
                        } catch (_: Exception) {
                            null
                        }
                    }

                    if (callResult != null && callResult.isSuccessful) {
                        val body = callResult.body() ?: return null
                        tokenStore.saveTokens(body.access, body.refresh ?: refreshToken)
                        return response.request.newBuilder()
                            .header("Authorization", "Bearer ${body.access}")
                            .build()
                    } else {
                        tokenStore.clearTokens()
                        return null
                    }
                }
            }
        }

        val okHttp = OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(logging)
            .authenticator(tokenAuthenticator)
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(90, TimeUnit.SECONDS)
            .writeTimeout(90, TimeUnit.SECONDS)
            .build()

        return Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttp)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
    }

    private fun responseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }
}

fun <T> retrofit2.Response<T>.extractError(fallback: String = "Something went wrong. Please try again."): String {
    val raw = try {
        errorBody()?.string()
    } catch (_: Exception) {
        null
    }
    if (raw.isNullOrBlank()) return fallback
    return try {
        val element = kotlinx.serialization.json.Json.parseToJsonElement(raw)
        extractHumanMessage(element) ?: fallback
    } catch (_: Exception) {
        if (raw.trimStart().startsWith("<")) fallback else raw.take(160).trim()
    }
}

private fun extractHumanMessage(element: kotlinx.serialization.json.JsonElement): String? {
    return when (element) {
        is kotlinx.serialization.json.JsonPrimitive -> element.content.takeIf { it.isNotBlank() }
        is kotlinx.serialization.json.JsonArray -> element.firstOrNull()?.let { extractHumanMessage(it) }
        is kotlinx.serialization.json.JsonObject -> {
            val priorityKeys = listOf("detail", "error", "message", "non_field_errors")
            for (k in priorityKeys) {
                element[k]?.let { return extractHumanMessage(it) }
            }
            element.values.firstOrNull()?.let { extractHumanMessage(it) }
        }
    }
}
