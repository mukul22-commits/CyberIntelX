package com.cyberintelx.data

import android.content.Context
import android.net.Uri
import androidx.work.*
import java.util.concurrent.TimeUnit

class ComplaintOfflineWorker(
    context: Context,
    workerParams: WorkerParameters,
) : CoroutineWorker(context, workerParams) {

    override suspend fun doWork(): Result {
        val referenceNumber = inputData.getString(KEY_REFERENCE_NUMBER) ?: return Result.failure()
        val fileUriString = inputData.getString(KEY_FILE_URI) ?: return Result.failure()
        val fileName = inputData.getString(KEY_FILE_NAME) ?: return Result.failure()
        val mimeType = inputData.getString(KEY_MIME_TYPE) ?: return Result.failure()

        val repository = ComplaintRepository(applicationContext)
        val fileUri = Uri.parse(fileUriString)

        return when (val result = repository.uploadEvidence(referenceNumber, fileUri, fileName, mimeType)) {
            is Result.Success -> {
                val outputData = workDataOf(KEY_REFERENCE_NUMBER to referenceNumber, KEY_FILENAME to result.get()["filename"])
                Result.success(outputData)
            }
            is Result.Failure -> {
                if (runAttemptCount < 3) Result.retry() else Result.failure()
            }
        }
    }

    companion object {
        const val KEY_REFERENCE_NUMBER = "reference_number"
        const val KEY_FILE_URI = "file_uri"
        const val KEY_FILE_NAME = "file_name"
        const val KEY_MIME_TYPE = "mime_type"
        const val KEY_FILENAME = "filename"

        fun enqueueEvidenceUpload(
            context: Context, referenceNumber: String, fileUri: Uri, fileName: String, mimeType: String,
        ) {
            val inputData = workDataOf(
                KEY_REFERENCE_NUMBER to referenceNumber,
                KEY_FILE_URI to fileUri.toString(),
                KEY_FILE_NAME to fileName,
                KEY_MIME_TYPE to mimeType,
            )
            val constraints = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()
            val workRequest = OneTimeWorkRequestBuilder<ComplaintOfflineWorker>()
                .setInputData(inputData)
                .setConstraints(constraints)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .addTag("evidence_upload")
                .build()

            WorkManager.getInstance(context).enqueueUniqueWork(
                "evidence_upload_${referenceNumber}_${System.currentTimeMillis()}",
                ExistingWorkPolicy.KEEP,
                workRequest,
            )
        }
    }
}
