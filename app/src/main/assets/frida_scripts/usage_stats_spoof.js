/* Frida Script: UsageStats Spoofing
   Targets: android.app.usage.UsageStatsManager
   Purpose: Report artificial foreground time for a specific package.
*/

Java.perform(function () {
    const UsageStatsManager = Java.use('android.app.usage.UsageStatsManager');
    const UsageStats = Java.use('android.app.usage.UsageStats');

    // Hook queryUsageStats to return a spoofed list
    UsageStatsManager.queryUsageStats.overload('int', 'long', 'long').implementation = function (interval, start, end) {
        console.log("[!] Intercepted queryUsageStats call.");
        
        // Call original to get the real list first
        var statsList = this.queryUsageStats(interval, start, end);
        
        // Iterate and modify the target game's playtime
        for (var i = 0; i < statsList.size(); i++) {
            var stats = Java.cast(statsList.get(i), UsageStats);
            // Replace with actual package name during testing
            const targetPackage = "com.target.game.package";
            if (stats.getPackageName() === targetPackage) {
                console.log("[+] Spoofing playtime for: " + stats.getPackageName());
                
                // Set total time in foreground to 2 hours (in milliseconds)
                stats.mTotalTimeInForeground.value = Java.toLong(7200000); 
            }
        }
        return statsList;
    };
});
