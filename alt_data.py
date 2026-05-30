from brightdata import BrightDataClient
import asyncio

async def main():
    async with BrightDataClient() as client:
        videos = await client.scrape.youtube.videos(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            transcription_language="English"
        )
        channels = await client.scrape.youtube.channels(
            url="https://www.youtube.com/@MrBeast/about"
        )
        comments = await client.scrape.youtube.comments(
            url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", num_of_comments=100
        )

        print(videos)
        print(channels)
        print(comments)

asyncio.run(main())