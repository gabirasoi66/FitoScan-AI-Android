package com.fitoscan.ai

import okhttp3.Call
import okhttp3.Callback
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import java.io.IOException
import java.util.concurrent.TimeUnit

class ApiTransport internal constructor(
    private val client: OkHttpClient,
    private val endpoint: String
) {
    constructor() : this(OkHttpClient.Builder()
        .connectTimeout(NetworkConfig.CONNECT_TIMEOUT_SECONDS, TimeUnit.SECONDS)
        .readTimeout(NetworkConfig.READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
        .writeTimeout(NetworkConfig.READ_TIMEOUT_SECONDS, TimeUnit.SECONDS)
        .build(), NetworkConfig.BASE_URL + NetworkConfig.ANALYZE_PATH)

    fun postJson(jsonBody: String, callback: (Result<String>) -> Unit) {
        val request = Request.Builder()
            .url(endpoint)
            .post(jsonBody.toRequestBody("application/json; charset=utf-8".toMediaType()))
            .build()

        client.newCall(request).enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) = callback(Result.failure(e))
            override fun onResponse(call: Call, response: Response) {
                val result = try {
                    response.use {
                        val body = it.body?.string().orEmpty()
                        if (it.isSuccessful) Result.success(body)
                        else Result.failure(IOException("HTTP ${it.code}"))
                    }
                } catch (e: IOException) {
                    Result.failure(e)
                }
                callback(result)
            }
        })
    }
}
