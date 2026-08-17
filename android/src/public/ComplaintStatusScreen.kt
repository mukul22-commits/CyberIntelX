package com.cyberintelx.public

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class ComplaintStatusData(
    val referenceNumber: String,
    val category: String,
    val status: String,
    val statusLabel: String,
    val createdAt: String,
    val updatedAt: String,
    val evidenceCount: Int = 0,
)

data class ComplaintUpdate(
    val message: String,
    val createdAt: String,
    val createdBy: String?,
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComplaintStatusScreen(
    complaint: ComplaintStatusData,
    updates: List<ComplaintUpdate>,
    onBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Complaint Status") },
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
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                ),
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Reference Number", style = MaterialTheme.typography.labelMedium)
                    Text(
                        text = complaint.referenceNumber,
                        style = MaterialTheme.typography.headlineMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }
            }

            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("Status", style = MaterialTheme.typography.labelMedium)
                    Text(complaint.statusLabel, style = MaterialTheme.typography.titleLarge)
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Category: ${complaint.category.replace("_", " ").replaceFirstChar { it.uppercase() }}",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Text(
                        text = "Filed: ${complaint.createdAt}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (complaint.evidenceCount > 0) {
                        Text(
                            text = "Evidence files: ${complaint.evidenceCount}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            if (updates.isNotEmpty()) {
                Text("Updates", style = MaterialTheme.typography.titleMedium)
                updates.forEach { update ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(12.dp)) {
                            Text(update.message, style = MaterialTheme.typography.bodyMedium)
                            Text(
                                text = update.createdAt,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            } else {
                Text(
                    text = "No updates yet. You will be notified when there is progress.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
            ) {
                Column(modifier = Modifier.padding(16.dp)) {
                    Text("What happens next?", style = MaterialTheme.typography.titleSmall)
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "1. Your complaint will be reviewed by our team\n" +
                                "2. You may be contacted for additional information\n" +
                                "3. If verified, a case will be created\n" +
                                "4. You can track progress using your reference number",
                        style = MaterialTheme.typography.bodySmall,
                    )
                }
            }
        }
    }
}
