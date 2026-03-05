package com.apex.sentinel

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.apex.sentinel.ui.theme.ApexSentinelTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            ApexSentinelTheme {
                PentestTabbedInterface()
            }
        }
    }
}

@Composable
fun PentestTabbedInterface() {
    var selectedTabIndex by remember { mutableIntStateOf(0) }
    
    val tabTitles = listOf("S2S/API", "UsageStats", "Integrity", "Advanced Ops")

    Column(modifier = Modifier.padding(16.dp)) {
        TabRow(selectedTabIndex = selectedTabIndex) {
            tabTitles.forEachIndexed { index, title ->
                Tab(
                    selected = selectedTabIndex == index,
                    onClick = { selectedTabIndex = index },
                    text = { Text(text = title) }
                )
            }
        }
        
        when (selectedTabIndex) {
            0 -> S2SInterceptionContent()
            1 -> UsageStatsContent()
            2 -> DeviceIntegrityContent()
            3 -> AdvancedOpsContent()
        }
    }
}

@Composable
fun S2SInterceptionContent() {
    val testVectors = listOf(
        TestVector(
            "HMAC-SHA256 Signature Bypass",
            "Test for secret salt exposure in decompiled APKs",
            "Capture HMAC keys via Frida hook on javax.crypto.Mac",
            "hmac_sniffer.js"
        ),
        TestVector(
            "Replay Attack (Nonce Enumeration)",
            "Verify if backend rejects duplicate transaction IDs",
            "Resend captured milestone packets to test deduplication",
            "burp_repeater"
        ),
        TestVector(
            "IDOR (Insecure Direct Object Reference)",
            "Modify user_id in milestone packets to credit other accounts",
            "Change user_id parameter in intercepted S2S postback",
            "parameter_tampering"
        ),
        TestVector(
            "S2S Postback Spoofing",
            "Replay milestone reports via Burp Suite",
            "Capture and replay legitimate S2S postbacks",
            "replay_attack"
        )
    )
    
    TestVectorList(testVectors)
}

@Composable
fun UsageStatsContent() {
    val testVectors = listOf(
        TestVector(
            "UsageStatsManager Spoofing",
            "Bypass UsageStatsManager by returning artificial playtime",
            "Hook queryUsageStats() to return 2 hours for target package",
            "usage_stats_spoof.js"
        ),
        TestVector(
            "MOVE_TO_FOREGROUND Injection",
            "Simulate OS-level events to fool SDKs monitoring granular timing",
            "Inject foreground events with custom timestamps",
            "foreground_injection"
        ),
        TestVector(
            "Tracking Failure Simulation",
            "Test how platform handles permission revocation",
            "Revoke GET_USAGE_STATS via adb appops",
            "adb_permission"
        ),
        TestVector(
            "Local Memory Hacking",
            "Use GameGuardian to modify XP/level values in memory",
            "Search and modify player level directly in game memory",
            "gameguardian"
        )
    )
    
    TestVectorList(testVectors)
}

@Composable
fun DeviceIntegrityContent() {
    val testVectors = listOf(
        TestVector(
            "TrickyStore / Hardware Attestation",
            "Spoof Keymaster/KeyMint TEE to pass Strong Integrity checks",
            "Use hardware keybox from genuine device to sign tokens",
            "trickystore"
        ),
        TestVector(
            "Zygisk / Shamiko",
            "Advanced root hiding from reward platform SDKs",
            "Inject into Zygote process to hide Magisk traces",
            "zygisk"
        ),
        TestVector(
            "Play Integrity Token Interception",
            "Capture integrity token for replay testing",
            "Hook IntegrityTokenResponse.token() to capture signed token",
            "integrity_token_interceptor.js"
        ),
        TestVector(
            "RASP Bypass Detection",
            "Test if app detects debuggers, emulators, or custom ROMs",
            "Run on rooted device/emulator and monitor detection logic",
            "rasp_check"
        )
    )
    
    TestVectorList(testVectors)
}

@Composable
fun AdvancedOpsContent() {
    val testVectors = listOf(
        TestVector(
            "TOCTOU (Race Condition)",
            "Exploit delay between milestone check and DB update to double-claim",
            "Trigger milestone event twice in rapid succession",
            "race_condition"
        ),
        TestVector(
            "Intent Redirection",
            "Trigger internal activities directly via adb, bypassing gameplay",
            "adb shell am start -n com.target.game/.activities.RewardClaimActivity",
            "intent_redirection"
        ),
        TestVector(
            "Deep Link Fuzzing",
            "Send malformed/high-value parameters through reward:// URIs",
            "Test reward://claim?amount=99999 for parameter validation",
            "deep_link_fuzzing"
        ),
        TestVector(
            "WebView Hijacking",
            "Inject JavaScript into WebView to simulate 'Claim' clicks",
            "MITM or local file access to inject claim automation",
            "webview_hijack"
        )
    )
    
    TestVectorList(testVectors)
}

data class TestVector(
    val title: String,
    val description: String,
    val method: String,
    val scriptName: String
)

@Composable
fun TestVectorList(vectors: List<TestVector>) {
    LazyColumn(
        contentPadding = PaddingValues(8.dp)
    ) {
        items(vectors) { vector ->
            TestVectorCard(vector = vector)
        }
    }
}

@Composable
fun TestVectorCard(vector: TestVector) {
    Card(
        modifier = Modifier.padding(8.dp),
        colors = CardDefaults.cardColors(
            containerColor = Color(0xFF1E1E1E)
        )
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Text(
                text = vector.title,
                color = Color.White,
                style = androidx.compose.material3.MaterialTheme.typography.titleMedium
            )
            Text(
                text = vector.description,
                color = Color.LightGray,
                style = androidx.compose.material3.MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(vertical = 4.dp)
            )
            Text(
                text = "Method: ${vector.method}",
                color = Color(0xFF4CAF50),
                style = androidx.compose.material3.MaterialTheme.typography.bodySmall
            )
            Text(
                text = "Script: ${vector.scriptName}",
                color = Color(0xFF2196F3),
                style = androidx.compose.material3.MaterialTheme.typography.bodySmall
            )
        }
    }
}
