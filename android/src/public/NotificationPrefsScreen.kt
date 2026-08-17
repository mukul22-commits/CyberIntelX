package com.cyberintelx.public

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationPrefsScreen(
    initialInApp: Boolean = true,
    initialEmail: Boolean = false,
    onSave: (inApp: Boolean, email: Boolean) -> Unit,
    onBack: () -> Unit,
) {
    var inAppEnabled by remember { mutableStateOf(initialInApp) }
    var emailEnabled by remember { mutableStateOf(initialEmail) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Notification Preferences") },
                navigationIcon = {
                    TextButton(onClick = onBack) { Text("Back") }
                },
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier.fillMaxSize().padding(padding).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(
                text = "Choose how you want to receive updates about your complaint.",
                style = MaterialTheme.typography.bodyMedium,
            )

            Card(modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(16.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("In-App Notifications", style = MaterialTheme.typography.titleMedium)
                        Text("Receive notifications within the app", style = MaterialTheme.typography.bodySmall)
                    }
                    Switch(checked = inAppEnabled, onCheckedChange = { inAppEnabled = it })
                }
            }

            Card(modifier = Modifier.fillMaxWidth()) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(16.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text("Email Notifications", style = MaterialTheme.typography.titleMedium)
                        Text("Receive updates via email", style = MaterialTheme.typography.bodySmall)
                    }
                    Switch(checked = emailEnabled, onCheckedChange = { emailEnabled = it })
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            Button(onClick = { onSave(inAppEnabled, emailEnabled) }, modifier = Modifier.fillMaxWidth()) {
                Text("Save Preferences")
            }
        }
    }
}
