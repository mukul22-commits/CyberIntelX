package com.cyberintelx.data

import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

data class ComplaintCreateRequest(
    val category: String,
    val description: String,
    val incidentDatetime: String,
    val contactName: String,
    val contactPhone: String? = null,
    val contactEmail: String? = null,
    val contactConsent: Boolean = false,
    val suspectedChannel: String? = null,
    val incidentLocation: Map<String, Double>? = null,
)

data class ComplaintResponse(
    val id: String,
    val referenceNumber: String,
    val category: String,
    val status: String,
    val statusLabel: String,
    val createdAt: String,
)

data class ComplaintDetailResponse(
    val id: String,
    val referenceNumber: String,
    val category: String,
    val description: String,
    val incidentDatetime: String,
    val status: String,
    val statusLabel: String,
    val evidenceFiles: List<Map<String, Any>>,
    val createdAt: String,
    val updatedAt: String,
)

class ComplaintRepository(private val context: Context) {

    private val client = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .build()

    private val baseUrl = "http://10.0.2.2:8000/api/v1/public"

    suspend fun createComplaint(request: ComplaintCreateRequest): Result<ComplaintResponse> =
        withContext(Dispatchers.IO) {
            try {
                val jsonBody = JSONObject().apply {
                    put("category", request.category)
                    put("description", request.description)
                    put("incident_datetime", request.incidentDatetime)
                    put("contact_name", request.contactName)
                    request.contactPhone?.let { put("contact_phone", it) }
                    request.contactEmail?.let { put("contact_email", it) }
                    put("contact_consent", request.contactConsent)
                    request.suspectedChannel?.let { put("suspected_channel", it) }
                    request.incidentLocation?.let { loc ->
                        put("incident_location", JSONObject(loc))
                    }
                }

                val body = jsonBody.toString().toRequestBody("application/json".toMediaTypeOrNull())
                val httpRequest = Request.Builder().url("$baseUrl/complaints").post(body).build()
                val response = client.newCall(httpRequest).execute()
                val responseBody = response.body?.string() ?: throw Exception("Empty response")

                if (response.isSuccessful) {
                    val json = JSONObject(responseBody)
                    Result.success(
                        ComplaintResponse(
                            id = json.getString("id"),
                            referenceNumber = json.getString("reference_number"),
                            category = json.getString("category"),
                            status = json.getString("status"),
                            statusLabel = json.getString("status_label"),
                            createdAt = json.getString("created_at"),
                        )
                    )
                } else {
                    Result.failure(Exception("HTTP ${response.code}: $responseBody"))
                }
            } catch (e: Exception) {
                Result.failure(e)
            }
        }

    suspend fun trackComplaint(referenceNumber: String): Result<ComplaintDetailResponse> =
        withContext(Dispatchers.IO) {
            try {
                val httpRequest = Request.Builder().url("$baseUrl/complaints/$referenceNumber").get().build()
                val response = client.newCall(httpRequest).execute()
                val responseBody = response.body?.string() ?: throw Exception("Empty response")

                if (response.isSuccessful) {
                    val json = JSONObject(responseBody)
                    val evidenceFiles = mutableListOf<Map<String, Any>>()
                    json.optJSONArray("evidence_files")?.let { arr ->
                        for (i in 0 until arr.length()) {
                            val obj = arr.getJSONObject(i)
                            evidenceFiles.add(mapOf("filename" to obj.optString("filename"), "size" to obj.optLong("size", 0)))
                        }
                    }
                    Result.success(
                        ComplaintDetailResponse(
                            id = json.getString("id"),
                            referenceNumber = json.getString("reference_number"),
                            category = json.getString("category"),
                            description = json.getString("description"),
                            incidentDatetime = json.getString("incident_datetime"),
                            status = json.getString("status"),
                            statusLabel = json.getString("status_label"),
                            evidenceFiles = evidenceFiles,
                            createdAt = json.getString("created_at"),
                            updatedAt = json.getString("updated_at"),
                        )
                    )
                } else {
                    Result.failure(Exception("HTTP ${response.code}: $responseBody"))
                }
            } catch (e: Exception) {
                Result.failure(e)
            }
        }

    suspend fun uploadEvidence(
        referenceNumber: String, fileUri: Uri, fileName: String, mimeType: String,
    ): Result<Map<String, String>> =
        withContext(Dispatchers.IO) {
            try {
                val inputStream = context.contentResolver.openInputStream(fileUri) ?: throw Exception("Cannot open file")
                val requestBody = inputStream.readBytes().toRequestBody(mimeType.toMediaTypeOrNull())
                val multipartBody = MultipartBody.Builder()
                    .setType(MultipartBody.FORM)
                    .addFormDataPart("file", fileName, requestBody)
                    .build()

                val httpRequest = Request.Builder()
                    .url("$baseUrl/complaints/$referenceNumber/evidence")
                    .post(multipartBody)
                    .build()

                val response = client.newCall(httpRequest).execute()
                val responseBody = response.body?.string() ?: throw Exception("Empty response")

                if (response.isSuccessful) {
                    val json = JSONObject(responseBody)
                    Result.success(mapOf("filename" to json.getString("filename"), "stored_name" to json.getString("stored_name")))
                } else {
                    Result.failure(Exception("HTTP ${response.code}: $responseBody"))
                }
            } catch (e: Exception) {
                Result.failure(e)
            }
        }

    suspend fun updateNotificationPrefs(
        referenceNumber: String, inApp: Boolean? = null, email: Boolean? = null,
    ): Result<Map<String, Boolean>> =
        withContext(Dispatchers.IO) {
            try {
                val jsonBody = JSONObject()
                inApp?.let { jsonBody.put("in_app", it) }
                email?.let { jsonBody.put("email", it) }
                val body = jsonBody.toString().toRequestBody("application/json".toMediaTypeOrNull())
                val httpRequest = Request.Builder()
                    .url("$baseUrl/complaints/$referenceNumber/notification-preferences")
                    .put(body).build()
                val response = client.newCall(httpRequest).execute()
                val responseBody = response.body?.string() ?: throw Exception("Empty response")

                if (response.isSuccessful) {
                    val json = JSONObject(responseBody)
                    Result.success(mapOf("in_app" to json.getBoolean("notification_in_app"), "email" to json.getBoolean("notification_email")))
                } else {
                    Result.failure(Exception("HTTP ${response.code}: $responseBody"))
                }
            } catch (e: Exception) {
                Result.failure(e)
            }
        }
}
