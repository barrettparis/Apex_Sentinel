/* Frida Script: Play Integrity Token Interceptor
   Purpose: Capture the signed integrity token for Replay Attack testing.
*/

Java.perform(function () {
    const IntegrityTokenResponse = Java.use('com.google.android.play.core.integrity.IntegrityTokenResponse');

    IntegrityTokenResponse.token.implementation = function () {
        const token = this.token();
        console.log("[!] Captured Play Integrity Token: \n" + token);
        // You can now use this token in a Burp Suite Repeater attack
        return token;
    };
});
