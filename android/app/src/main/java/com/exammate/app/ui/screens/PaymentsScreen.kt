package com.exammate.app.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.AccountBalanceWallet
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.exammate.app.data.model.BillingPlanDto
import com.exammate.app.data.model.UsageAccountDto
import com.exammate.app.ui.components.ExamCard
import com.exammate.app.ui.components.StatusBadge
import com.exammate.app.ui.components.TintedIconBox
import com.exammate.app.ui.theme.EmeraldSuccess

private const val GATEWAY_UPI_ID = "sagnikriju.ghosh2023@okicici"

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PaymentsScreen(
    account: UsageAccountDto?,
    plans: List<BillingPlanDto>,
    onBack: () -> Unit
) {
    val context = LocalContext.current
    var statusMessage by remember { mutableStateOf<String?>(null) }

    val upiLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.StartActivityForResult()
    ) { result ->
        val response = result.data?.getStringExtra("response").orEmpty()
        statusMessage = when {
            response.contains("Status=SUCCESS", ignoreCase = true) ->
                "Payment successful. Your plan will be activated shortly."
            response.contains("Status=SUBMITTED", ignoreCase = true) ->
                "Payment submitted and pending confirmation."
            response.contains("Status=FAILURE", ignoreCase = true) ->
                "Payment failed or was declined by your UPI app."
            else -> "Payment cancelled."
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
                title = { Text("Plans & Payments") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .background(MaterialTheme.colorScheme.background),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (account != null) {
                item {
                    ExamCard {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            TintedIconBox(Icons.Default.AccountBalanceWallet, MaterialTheme.colorScheme.primary)
                            Spacer(Modifier.width(12.dp))
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    "Current Plan: ${account.planTier.replaceFirstChar { it.uppercase() }}",
                                    style = MaterialTheme.typography.titleMedium
                                )
                                Text(
                                    "${account.creditsRemaining} of ${account.monthlyCreditsLimit} credits remaining",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            StatusBadge("Active", EmeraldSuccess)
                        }
                    }
                }
            }

            if (!statusMessage.isNullOrBlank()) {
                item {
                    Surface(
                        color = MaterialTheme.colorScheme.primaryContainer,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            statusMessage!!,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                            modifier = Modifier.padding(14.dp)
                        )
                    }
                }
            }

            items(plans, key = { it.id }) { plan ->
                val isCurrent = account?.planTier == plan.planTier
                ExamCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(plan.name, style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                        Text(
                            if (plan.priceInr == 0) "Free" else "₹${plan.priceInr}",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.primary,
                            fontWeight = FontWeight.Bold
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    PlanFeatureRow("${plan.monthlyCredits} monthly AI study credits")
                    PlanFeatureRow("${plan.ocrPagesLimit} OCR pages per month")
                    PlanFeatureRow("${plan.exportsLimit} PDF exports per month")
                    Spacer(Modifier.height(14.dp))

                    if (isCurrent) {
                        OutlinedButton(
                            onClick = {},
                            enabled = false,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth().height(46.dp)
                        ) {
                            Text("Current Plan")
                        }
                    } else if (plan.priceInr > 0) {
                        Button(
                            onClick = {
                                val uri = Uri.Builder()
                                    .scheme("upi")
                                    .authority("pay")
                                    .appendQueryParameter("pa", GATEWAY_UPI_ID)
                                    .appendQueryParameter("pn", "ExamMate")
                                    .appendQueryParameter("tn", "ExamMate ${plan.name}")
                                    .appendQueryParameter("am", "${plan.priceInr}.00")
                                    .appendQueryParameter("cu", "INR")
                                    .build()
                                val intent = Intent(Intent.ACTION_VIEW, uri)
                                try {
                                    upiLauncher.launch(Intent.createChooser(intent, "Pay with UPI"))
                                } catch (_: Exception) {
                                    statusMessage = "No UPI app installed on this device."
                                }
                            },
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth().height(48.dp)
                        ) {
                            Text("Pay by UPI · ₹${plan.priceInr}", fontWeight = FontWeight.SemiBold)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PlanFeatureRow(text: String) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.padding(vertical = 3.dp)
    ) {
        Icon(
            Icons.Default.Check,
            contentDescription = null,
            tint = EmeraldSuccess,
            modifier = Modifier.size(16.dp)
        )
        Spacer(Modifier.width(8.dp))
        Text(
            text,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}
