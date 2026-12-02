package com.fitoscan.ai

import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.SocketPolicy
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit

class AnalysisTransportTest {
    private fun images(n: Int) = (1..n).map { PreparedImage("image/jpeg", "aW1hZ2U" + it, 96, 72) }

    @Test fun contractPreservesCountOrderMimeAndContext() {
        for (n in 1..4) {
            val photos = images(n)
            val payload = JSONObject(AnalysisContract.buildRequest(photos, AnalysisContext("tomate", "vegetatie")))
            val array = payload.getJSONArray("images")
            assertEquals(n, array.length())
            photos.forEachIndexed { index, photo ->
                assertEquals("data:image/jpeg;base64," + photo.base64, array.getString(index))
            }
            assertEquals("tomate", payload.getJSONObject("context").getString("crop"))
            assertEquals("vegetatie", payload.getJSONObject("context").getString("stage"))
        }
    }

    @Test fun contractRejectsZeroAndFivePhotos() {
        for (n in listOf(0, 5)) {
            try {
                AnalysisContract.buildRequest(images(n))
                fail("Invalid photo count accepted: $n")
            } catch (_: IllegalArgumentException) { }
        }
    }

    private fun withServer(response: MockResponse, check: (Result<String>, MockWebServer) -> Unit) {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(response)
            val client = OkHttpClient.Builder()
                .retryOnConnectionFailure(false)
                .callTimeout(5, TimeUnit.SECONDS)
                .build()
            try {
                val results = LinkedBlockingQueue<Result<String>>()
                ApiTransport(client, server.url("/analyze").toString())
                    .postJson(AnalysisContract.buildRequest(images(4))) { results.add(it) }
                val result = results.poll(8, TimeUnit.SECONDS) ?: error("No transport callback")
                check(result, server)
                assertNull("Unexpected second callback", results.poll(200, TimeUnit.MILLISECONDS))
            } finally {
                client.dispatcher.executorService.shutdown()
                client.connectionPool.evictAll()
            }
        }
    }

    @Test fun postFourImagesAndParseSuccess() {
        val body = """{"ok":true,"data":{"plant":"Tomate","confidence":"Medie","status":"observație"}}"""
        withServer(MockResponse().setResponseCode(200).setBody(body)) { response, server ->
            val request = server.takeRequest(2, TimeUnit.SECONDS) ?: error("No request")
            assertEquals("POST", request.method)
            assertEquals("/analyze", request.path)
            assertTrue(request.getHeader("Content-Type").orEmpty().startsWith("application/json"))
            val photos = JSONObject(request.body.readUtf8()).getJSONArray("images")
            assertEquals(4, photos.length())
            assertEquals(1, server.requestCount)
            val parsed = AnalysisResponseParser.parse(response.getOrThrow())
            assertEquals("Tomate", parsed.plant.commonName)
            assertEquals(Certainty.MEDIUM, parsed.plant.certainty)
        }
    }

    @Test fun http503ReturnsFailureWithoutLeakingBody() {
        withServer(MockResponse().setResponseCode(503).setBody("internal-debug-fixture")) { response, server ->
            assertTrue(response.isFailure)
            assertEquals("HTTP 503", response.exceptionOrNull()?.message)
            assertEquals(1, server.requestCount)
        }
    }

    @Test fun disconnectedResponseBodyReturnsFailure() {
        withServer(MockResponse().setBody("x".repeat(8192))
            .setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY)) { response, _ ->
            assertTrue(response.isFailure)
        }
    }

    @Test fun disconnectedConnectionReturnsFailure() {
        withServer(MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AT_START)) { response, _ ->
            assertTrue(response.isFailure)
        }
    }

    @Test fun malformedOrRejectedResponsesAreNotDiagnoses() {
        for (raw in listOf("not-json", """{"ok":false,"error":"test"}""", """{"ok":true}""")) {
            assertTrue(runCatching { AnalysisResponseParser.parse(raw) }.isFailure)
        }
    }
}
