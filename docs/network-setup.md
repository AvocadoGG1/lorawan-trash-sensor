# Setting up The Things Stack

[Back to the README](../README.md)

This section connects a gateway and a rev A sensor to The Things Stack (Community Edition). The gateway steps follow the demo in the video [LoRa & LoRaWAN Explained! TTN Gateway & Device Setup - Cicerone Board Demo](https://www.youtube.com/watch?v=XvrVjpQBSL0&t=467s). The device steps come from this project's firmware and have not been tested on hardware yet, because the rev A board has not been built.

## 1. Add the gateway

These steps are for The Things Indoor Gateway. You may not need your own gateway if one is already in range, so check The Things Network map first. Avoid single-channel boards sold as "gateways": they are not LoRaWAN compliant and are not supported by The Things Network.

1. Power up the gateway. Hold the **reset** button on the bottom for 5 seconds, then hold the **setup** button on top for 10 seconds. This creates a Wi-Fi access point.
2. Join that access point, using the password on the back of the gateway.
3. Open a browser and go to `192.168.4.1`. Select your own Wi-Fi network, enter its password, and choose **Save and reboot**.
4. Create or sign in to a free Community Edition account. Pick the region closest to you and open the **Console**.
5. Go to **Gateways** and add a gateway.
6. Enter the **gateway EUI** from the back of the unit. Add `FF` after the first six digits so it is the correct length.
7. Enter the **claim ID**, which is the gateway's Wi-Fi password.
8. Choose a **gateway ID** of your own.
9. Choose the **frequency plan**. This project uses **US915, sub-band 2**.
10. Select **Claim gateway**. When the light on top turns solid green and "connect gateway" appears in **Live data**, the gateway is ready.


## 2. Add the end device

1. In the Console, create an **application**.
2. Open **Payload formatters → Uplink**, choose **Custom Javascript formatter**, paste the contents of `firmware/ttn_decoder.js`, and save.
3. Register an **end device** manually with these settings:
   - Activation mode: **OTAA**
   - Frequency plan: the same **US915, sub-band 2** plan as the gateway
   - LoRaWAN version: the one RAK documents for the RAK3172 firmware
4. Copy the **DevEUI**, **JoinEUI** and **AppKey** that the Console shows.
5. Connect a 3.3 V serial cable to header **J6**, power the board from the battery or USB-C, and open the port at **115200 baud**. Enter your keys (the module keeps them in flash):

   ```
   AT+DEVEUI=<16 hex characters>
   AT+APPEUI=<16 hex characters>
   AT+APPKEY=<32 hex characters>
   ATZ
   ```

6. Open the device's **Live data** tab. You should see a join, then an 8-byte uplink on port 2 with the decoded fill level.
