package com.cyberintelx.public

import android.net.Uri
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import java.time.LocalDateTime

data class ComplaintFormData(
    val category: String = "",
    val description: String = "",
    val incidentDateTime: LocalDateTime = LocalDateTime.now(),
    val incidentLocation: LatLong? = null,
    val contactName: String = "",
    val contactPhone: String = "",
    val contactEmail: String = "",
    val contactConsent: Boolean = false,
    val suspectedChannel: String = "",
    val attachments: List<Uri> = emptyList(),
)

data class LatLong(val latitude: Double, val longitude: Double)

val COMPLAINT_CATEGORIES = listOf(
    "financial_fraud" to "Financial Fraud",
    "upi_payment_fraud" to "UPI / Payment Fraud",
    "phishing" to "Phishing",
    "account_compromise" to "Account Compromise",
    "identity_theft" to "Identity Theft",
    "social_media_abuse" to "Social Media Abuse",
    "cyber_stalking" to "Cyber Stalking",
    "extortion" to "Extortion",
    "malware" to "Malware",
    "ransomware" to "Ransomware",
    "data_theft" to "Data Theft",
    "ecommerce_fraud" to "E-Commerce Fraud",
    "investment_scam" to "Investment Scam",
    "impersonation" to "Impersonation",
    "other_cyber_enabled" to "Other Cyber-Enabled Crimes",
)

val SUSPECTED_CHANNELS = listOf(
    "email", "sms", "phone_call", "social_media", "website",
    "mobile_app", "messaging_app", "in_person", "other",
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComplaintFormScreen(
    onSubmit: (ComplaintFormData) -> Unit,
    onBack: () -> Unit,
) {
    var formData by remember { mutableStateOf(ComplaintFormData()) }
    var categoryExpanded by remember { mutableStateOf(false) }
    var channelExpanded by remember { mutableStateOf(false) }
    var validationError by remember { mutableStateOf<String?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("File a Complaint") },
                navigationIcon = {
                    TextButton(onClick = onBack) { Text("Back") }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "Report a Cybercrime",
                style = MaterialTheme.typography.headlineSmall,
            )
            Text(
                text = "All fields marked with * are required. Your information is protected.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            ExposedDropdownMenuBox(
                expanded = categoryExpanded,
                onExpandedChange = { categoryExpanded = it },
            ) {
                OutlinedTextField(
                    value = COMPLAINT_CATEGORIES.find { it.first == formData.category }?.second ?: "",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Category *") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = categoryExpanded) },
                    modifier = Modifier.menuAnchor().fillMaxWidth(),
                )
                ExposedDropdownMenu(
                    expanded = categoryExpanded,
                    onDismissRequest = { categoryExpanded = false },
                ) {
                    COMPLAINT_CATEGORIES.forEach { (key, label) ->
                        DropdownMenuItem(
                            text = { Text(label) },
                            onClick = {
                                formData = formData.copy(category = key)
                                categoryExpanded = false
                            },
                        )
                    }
                }
            }

            OutlinedTextField(
                value = formData.description,
                onValueChange = { formData = formData.copy(description = it) },
                label = { Text("Description *") },
                placeholder = { Text("Describe the cybercrime incident in detail...") },
                modifier = Modifier.fillMaxWidth().heightIn(min = 120.dp),
                minLines = 4,
            )

            OutlinedTextField(
                value = formData.contactName,
                onValueChange = { formData = formData.copy(contactName = it) },
                label = { Text("Your Name *") },
                modifier = Modifier.fillMaxWidth(),
            )

            OutlinedTextField(
                value = formData.contactPhone,
                onValueChange = { formData = formData.copy(contactPhone = it) },
                label = { Text("Phone (optional)") },
                modifier = Modifier.fillMaxWidth(),
            )

            OutlinedTextField(
                value = formData.contactEmail,
                onValueChange = { formData = formData.copy(contactEmail = it) },
                label = { Text("Email (optional)") },
                modifier = Modifier.fillMaxWidth(),
            )

            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(
                    checked = formData.contactConsent,
                    onCheckedChange = { formData = formData.copy(contactConsent = it) },
                )
                Text(
                    text = "I consent to being contacted about this complaint",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }

            ExposedDropdownMenuBox(
                expanded = channelExpanded,
                onExpandedChange = { channelExpanded = it },
            ) {
                OutlinedTextField(
                    value = formData.suspectedChannel.ifEmpty { "Select channel" },
                    onValueChange = {},
                    readOnly = true,
                    label = { Text("Suspected Channel") },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = channelExpanded) },
                    modifier = Modifier.menuAnchor().fillMaxWidth(),
                )
                ExposedDropdownMenu(
                    expanded = channelExpanded,
                    onDismissRequest = { channelExpanded = false },
                ) {
                    SUSPECTED_CHANNELS.forEach { channel ->
                        DropdownMenuItem(
                            text = { Text(channel.replace("_", " ").replaceFirstChar { it.uppercase() }) },
                            onClick = {
                                formData = formData.copy(suspectedChannel = channel)
                                channelExpanded = false
                            },
                        )
                    }
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            Button(
                onClick = {
                    validationError = when {
                        formData.category.isEmpty() -> "Please select a category"
                        formData.description.length < 20 -> "Description must be at least 20 characters"
                        formData.contactName.isBlank() -> "Please enter your name"
                        else -> null
                    }
                    if (validationError == null) {
                        onSubmit(formData)
                    }
                },
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Submit Complaint")
            }

            validationError?.let { error ->
                Text(
                    text = error,
                    color = MaterialTheme.colorScheme.error,
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
    }
}
