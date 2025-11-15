import asyncio
from playwright.async_api import async_playwright
import json
import os
import platform
import datetime
import random
import requests
import base64

# Chrome remote debugging configuration
CHROME_DEBUG_PORT = 9222  # Port for remote debugging
CHROME_DEBUG_URL = f"http://localhost:{CHROME_DEBUG_PORT}"

async def main():
    async with async_playwright() as p:
        print("=" * 60)
        print("CONNECTING TO MANUALLY STARTED CHROME")
        print("=" * 60)
        print("Make sure Chrome is running with:")
        print(f'  chrome.exe --remote-debugging-port={CHROME_DEBUG_PORT} --user-data-dir="C:\\Users\\Hp\\chrome-automation-profile"')
        print("=" * 60)
        
        # First, check if Chrome is running with remote debugging and get WebSocket URL
        ws_url = None
        try:
            response = requests.get(f"{CHROME_DEBUG_URL}/json/version", timeout=2)
            if response.status_code == 200:
                data = response.json()
                ws_url = data.get('webSocketDebuggerUrl')
                print("✓ Chrome remote debugging is active")
                print(f"✓ WebSocket URL: {ws_url}")
            else:
                print("❌ Chrome remote debugging not responding")
                return
        except requests.exceptions.RequestException as e:
            print(f"❌ Cannot connect to Chrome remote debugging: {e}")
            print("\nPlease start Chrome with:")
            print(f'  chrome.exe --remote-debugging-port={CHROME_DEBUG_PORT} --user-data-dir="C:\\Users\\Hp\\chrome-automation-profile"')
            return
        except Exception as e:
            print(f"❌ Error: {e}")
            return
        
        if not ws_url:
            print("❌ Could not get WebSocket URL from Chrome")
            return
        
        try:
            # Connect to the existing Chrome instance using WebSocket URL
            print(f"\nConnecting to Chrome via WebSocket...")
            browser = await p.chromium.connect_over_cdp(ws_url)
            print("✓ Successfully connected to Chrome!")
            
            # Get the default context (the one from manually started Chrome)
            contexts = browser.contexts
            if contexts:
                context = contexts[0]
                print("✓ Using existing browser context")
            else:
                context = await browser.new_context()
                print("✓ Created new browser context")
            
            # Get or create a page
            pages = context.pages
            if pages:
                page = pages[0]
                print("✓ Using existing page")
            else:
                page = await context.new_page()
                print("✓ Created new page")
            
        except Exception as e:
            print(f"❌ Failed to connect to Chrome: {e}")
            print(f"\nError details: {type(e).__name__}: {str(e)}")
            print("\nMake sure:")
            print("1. Chrome is running with remote debugging enabled")
            print("2. No other program is using port 9222")
            print("3. Try closing and restarting Chrome with the command above")
            return

        # Step 1: Navigate to login page (or use existing page if already there)
        try:
            current_url = page.url
            if "auth.wyze.com/login" not in current_url:
                print("\nNavigating to Wyze Login Page...")
                await page.goto("https://auth.wyze.com/login", wait_until="domcontentloaded", timeout=60000)
                await page.wait_for_load_state("networkidle", timeout=60000)
            else:
                print(f"\nAlready on: {current_url}")
        except Exception as e:
            print(f"Error navigating: {e}")
            return
        
        print("=" * 60)
        print("PLEASE LOGIN MANUALLY:")
        print("1. Enter your email and password")
        print("2. Click the login button")
        print("3. Wait for the page to redirect after login")
        print("=" * 60)
        
        # Wait for user to complete login
        print("Waiting for you to complete login...")
        login_url = "auth.wyze.com/login"
        max_wait_time = 300
        wait_interval = 2
        waited_time = 0
        
        while login_url in page.url and waited_time < max_wait_time:
            await asyncio.sleep(wait_interval)
            waited_time += wait_interval
            if waited_time % 10 == 0:
                print(f"Still waiting for login... ({waited_time}s elapsed)")

        if login_url not in page.url:
            print("✓ Login detected! Waiting for page to fully load...")
            await page.wait_for_load_state("networkidle", timeout=60000)
            await asyncio.sleep(3)

        # Step 2: Navigate to Events page
        print("\nNavigating to Wyze Events Page...")
        await page.goto("https://my.wyze.com/events", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_load_state("networkidle", timeout=60000)
        await asyncio.sleep(3)
        
        print("=" * 60)
        print("EVENTS PAGE IS READY")
        print("Please click on a video/event")
        print("=" * 60)

        # Step 3: Wait for user to click on a video
        print("\nWaiting for you to click on a video...")
        print("(Timeout: 10 minutes)")
        
        video_detected = False
        try:
            await page.wait_for_selector('video', timeout=600000)
            print("✓ Video element detected!")
            video_detected = True
        except Exception as e:
            print(f"Timeout waiting for video element: {e}")
            print("Make sure you clicked on a video/event.")
            return

        # Step 4: Start recording when video element appears
        if video_detected:
            print("\n" + "=" * 60)
            print("VIDEO ELEMENT DETECTED - STARTING RECORDING")
            print("=" * 60)
            print("You clicked on a video! Starting recording now...")
            print("=" * 60)
            
            # Wait 2 seconds for video to initialize
            await asyncio.sleep(2)
            
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            os.makedirs("recordings", exist_ok=True)
            final_path = f"recordings/wyze_event_{timestamp}.mp4"
            
            # Try to use page.video.path() if available, otherwise use MediaRecorder
            print("Setting up video recording...")
            try:
                # Check if page has video recording (it won't when connected via CDP, but let's try)
                try:
                    video_path = await page.video.path()
                    if video_path:
                        print("✓ Using Playwright's built-in video recording")
                        # Recording is already active, just wait
                        print("✓✓✓ RECORDING STARTED! ✓✓✓")
                        print(f"Recording for 15 seconds...")
                        
                        for i in range(15, 0, -1):
                            print(f"  Recording... {i} seconds remaining", end='\r')
                            await asyncio.sleep(1)
                        print()
                        
                        # Get the video path and move it
                        video_path = await page.video.path()
                        if video_path and os.path.exists(video_path):
                            # Convert to MP4
                            try:
                                import subprocess
                                result = subprocess.run(
                                    ['ffmpeg', '-i', video_path, '-c', 'copy', final_path, '-y'],
                                    capture_output=True,
                                    text=True,
                                    timeout=30
                                )
                                if os.path.exists(final_path):
                                    os.remove(video_path)
                                    print(f"✓✓✓ Saved as MP4: {final_path} ✓✓✓")
                                else:
                                    os.rename(video_path, final_path.replace('.mp4', '.webm'))
                                    print(f"✓ Saved as WebM: {final_path.replace('.mp4', '.webm')}")
                            except:
                                os.rename(video_path, final_path.replace('.mp4', '.webm'))
                                print(f"✓ Saved as WebM: {final_path.replace('.mp4', '.webm')}")
                        return
                except:
                    # Page doesn't have video recording, use MediaRecorder
                    pass
                
                # Use MediaRecorder API as fallback
                print("Using MediaRecorder API...")
                recording_result = await page.evaluate("""
                    () => {
                        return new Promise((resolve, reject) => {
                            const video = document.querySelector('video');
                            if (!video) {
                                reject('Video element not found');
                                return;
                            }
                            
                            let stream = null;
                            if (video.captureStream) {
                                stream = video.captureStream(30);
                            } else if (video.mozCaptureStream) {
                                stream = video.mozCaptureStream(30);
                            }
                            
                            if (!stream) {
                                reject('captureStream not supported');
                                return;
                            }
                            
                            let mimeType = 'video/webm;codecs=vp9';
                            if (!MediaRecorder.isTypeSupported(mimeType)) {
                                mimeType = 'video/webm;codecs=vp8';
                                if (!MediaRecorder.isTypeSupported(mimeType)) {
                                    mimeType = 'video/webm';
                                }
                            }
                            
                            const chunks = [];
                            window._wyzeRecorderChunks = chunks;
                            
                            const mediaRecorder = new MediaRecorder(stream, { mimeType: mimeType || undefined });
                            
                            mediaRecorder.ondataavailable = (event) => {
                                if (event.data && event.data.size > 0) {
                                    chunks.push(event.data);
                                    window._wyzeRecorderChunks.push(event.data);
                                }
                            };
                            
                            mediaRecorder.onstop = () => {
                                window._wyzeRecordingReady = true;
                            };
                            
                            mediaRecorder.onerror = (event) => {
                                window._wyzeRecordingError = event.error ? event.error.message : 'unknown';
                            };
                            
                            try {
                                mediaRecorder.start(1000);
                                window._wyzeRecorder = mediaRecorder;
                                window._wyzeRecorderMimeType = mimeType || 'video/webm';
                                resolve('started');
                            } catch (err) {
                                reject('Failed to start: ' + err.message);
                            }
                        });
                    }
                """)
                
                if recording_result == 'started':
                    print("✓✓✓ RECORDING STARTED! ✓✓✓")
                    print(f"Recording for 15 seconds...")
                    
                    for i in range(15, 0, -1):
                        print(f"  Recording... {i} seconds remaining", end='\r')
                        await asyncio.sleep(1)
                    print()
                    
                    # Stop recording
                    print("Stopping recording...")
                    await page.evaluate("""
                        () => {
                            if (window._wyzeRecorder && window._wyzeRecorder.state === 'recording') {
                                window._wyzeRecorder.stop();
                            }
                        }
                    """)
                    
                    await asyncio.sleep(2)
                    
                    # Get the data
                    print("Retrieving video data...")
                    video_data = await page.evaluate("""
                        () => {
                            return new Promise((resolve, reject) => {
                                if (!window._wyzeRecorderChunks || window._wyzeRecorderChunks.length === 0) {
                                    reject('No chunks found');
                                    return;
                                }
                                
                                const mimeType = window._wyzeRecorderMimeType || 'video/webm';
                                const blob = new Blob(window._wyzeRecorderChunks, { type: mimeType });
                                
                                if (blob.size === 0) {
                                    reject('Blob is empty');
                                    return;
                                }
                                
                                const reader = new FileReader();
                                reader.onloadend = () => {
                                    resolve({
                                        success: true,
                                        data: reader.result.split(',')[1],
                                        size: blob.size
                                    });
                                };
                                reader.onerror = () => reject('Failed to read blob');
                                reader.readAsDataURL(blob);
                            });
                        }
                    """)
                    
                    if video_data and video_data.get('success') and video_data.get('data'):
                        webm_path = final_path.replace('.mp4', '.webm')
                        video_bytes = base64.b64decode(video_data['data'])
                        with open(webm_path, 'wb') as f:
                            f.write(video_bytes)
                        print(f"✓ Saved WebM: {webm_path} ({len(video_bytes)} bytes)")
                        
                        # Convert to MP4
                        try:
                            import subprocess
                            result = subprocess.run(
                                ['ffmpeg', '-i', webm_path, '-c', 'copy', final_path, '-y'],
                                capture_output=True,
                                text=True,
                                timeout=30
                            )
                            if os.path.exists(final_path) and os.path.getsize(final_path) > 0:
                                os.remove(webm_path)
                                print(f"✓✓✓ Converted to MP4: {final_path} ✓✓✓")
                            else:
                                print(f"⚠ Conversion failed, keeping WebM: {webm_path}")
                        except FileNotFoundError:
                            os.rename(webm_path, final_path)
                            print(f"⚠ Renamed to {final_path} (still WebM, install FFmpeg for MP4)")
                        except Exception as e:
                            print(f"⚠ Conversion error: {e}, keeping WebM: {webm_path}")
                        
                        print(f"\n✓✓✓ RECORDING COMPLETE! ✓✓✓")
                        print(f"Video: {final_path if os.path.exists(final_path) else webm_path}")
                    else:
                        print("⚠ Could not retrieve video data")
                else:
                    print(f"⚠ Recording failed: {recording_result}")
                    
            except Exception as e:
                print(f"❌ Error: {e}")
                import traceback
                traceback.print_exc()

        print("\n✓ Process complete!")
        print("Browser will stay open. Close it manually when done.")

# Run the script
asyncio.run(main())