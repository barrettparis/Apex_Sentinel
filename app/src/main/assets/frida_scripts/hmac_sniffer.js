/* Frida Script: HMAC Signature Sniffer
   Targets: javax.crypto.Mac
   Purpose: Capture Secret Keys and Payload strings used for S2S authentication.
*/

Java.perform(function () {
    const Mac = Java.use('javax.crypto.Mac');
    const SecretKeySpec = Java.use('javax.crypto.spec.SecretKeySpec');

    // Hook the initialization to catch the Secret Key
    Mac.init.overload('java.security.Key').implementation = function (key) {
        const keyBytes = Java.cast(key, SecretKeySpec).getEncoded();
        console.log("[!] HMAC Secret Key Found: " + bytesToHex(keyBytes));
        return this.init(key);
    };

    // Hook the update/doFinal to catch the payload being signed
    Mac.doFinal.overload('[B').implementation = function (data) {
        console.log("[!] HMAC Payload (Data to be signed): " + bytesToString(data));
        return this.doFinal(data);
    };
});

function bytesToHex(bytes) {
    const hex = [];
    for (let i = 0; i < bytes.length; i++) {
        hex.push((bytes[i] & 0xff).toString(16).padStart(2, '0'));
    }
    return hex.join('');
}

function bytesToString(bytes) {
    var out = "";
    for (var i = 0; i < bytes.length; i++) {
        out += String.fromCharCode(bytes[i] & 0xff);
    }
    return out;
}
