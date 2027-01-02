package com.exammate.app

import com.exammate.app.data.model.BillingPlanDto
import com.exammate.app.data.model.PaginatedResponse
import com.exammate.app.data.model.SendMessageResponse
import com.exammate.app.data.remote.extractError
import com.exammate.app.ui.components.formatDocCategory
import com.exammate.app.ui.components.formatDocStatus
import com.exammate.app.ui.components.formatExportType
import com.exammate.app.ui.components.formatTaskName
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assert.assertEquals
import org.junit.Test
import retrofit2.Response

class FormattersAndApiTest {

    @Test
    fun `formatDocStatus maps backend statuses to human labels`() {
        assertEquals("Ready", formatDocStatus("completed"))
        assertEquals("Processing", formatDocStatus("processing"))
        assertEquals("Needs OCR", formatDocStatus("scanned_unsupported"))
        assertEquals("Failed", formatDocStatus("failed"))
    }

    @Test
    fun `formatTaskName and formatExportType hide snake_case`() {
        assertEquals("AI Tutor", formatTaskName("rag_tutor"))
        assertEquals("Mock Paper", formatTaskName("mock_exam"))
        assertEquals("Mock Paper PDF", formatExportType("question_paper"))
        assertEquals("Past Paper", formatDocCategory("pyq"))
    }

    @Test
    fun `extractError parses DRF JSON cleanly`() {
        val err1 = Response.error<String>(
            400,
            """{"detail":"Invalid credentials"}""".toResponseBody("application/json".toMediaType())
        )
        assertEquals("Invalid credentials", err1.extractError())

        val err2 = Response.error<String>(
            400,
            """{"email":["Enter a valid email address."]}""".toResponseBody("application/json".toMediaType())
        )
        assertEquals("Enter a valid email address.", err2.extractError())

        val htmlErr = Response.error<String>(
            502,
            "<html><body>502 Bad Gateway</body></html>".toResponseBody("text/html".toMediaType())
        )
        assertEquals("Fallback error", htmlErr.extractError("Fallback error"))
    }

    @Test
    fun `chat sendMessage and billing plans JSON deserialize cleanly`() {
        val json = Json { ignoreUnknownKeys = true; coerceInputValues = true }
        val sendRaw = """
            {
              "conversation": {"id": "c1", "title": "Test Chat"},
              "user_message": {"id": "m1", "sender": "user", "content": "Hi"},
              "assistant_message": {"id": "m2", "sender": "assistant", "content": "Hello!"}
            }
        """.trimIndent()
        val parsedMsg = json.decodeFromString<SendMessageResponse>(sendRaw)
        assertEquals("Hi", parsedMsg.userMessage.content)
        assertEquals("Hello!", parsedMsg.assistantMessage.content)

        val plansRaw = """
            {
              "count": 1,
              "results": [
                {"id": "p1", "slug": "free", "plan_tier": "free", "name": "ExamAte Free", "price_inr": 0, "monthly_credits": 40, "ocr_pages_limit": 10, "exports_limit": 5}
              ]
            }
        """.trimIndent()
        val parsedPlans = json.decodeFromString<PaginatedResponse<BillingPlanDto>>(plansRaw)
        assertEquals(1, parsedPlans.results.size)
        assertEquals("ExamAte Free", parsedPlans.results.first().name)
    }
}
