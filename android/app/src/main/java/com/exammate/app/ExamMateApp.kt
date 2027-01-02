package com.exammate.app

import android.app.Application
import com.exammate.app.data.local.TokenStore
import com.exammate.app.data.remote.ApiClient

class ExamMateApp : Application() {
    lateinit var tokenStore: TokenStore
        private set

    lateinit var apiClient: ApiClient
        private set

    override fun onCreate() {
        super.onCreate()
        tokenStore = TokenStore(this)
        apiClient = ApiClient(tokenStore)
    }
}
