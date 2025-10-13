"""
Token Management Service (TMS)
Handles OAuth token lifecycle for all social media platforms
Implements secure token storage, proactive refresh, and 3-legged OAuth flows
"""

import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import json
import aiohttp
from cryptography.fernet import Fernet
import base64
import structlog

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from authlib.integrations.httpx_client import AsyncOAuth2Client

from app.core.config import settings
from app.core.database import get_db_session
from app.models.social_platforms import SocialPlatform, PlatformConnection, PlatformToken
from app.core.logging import security_logger

logger = structlog.get_logger()


class TokenEncryption:
    """AES-256 encryption for token storage"""

    def __init__(self):
        # Use AES-256 key from settings
        key = settings.ENCRYPTION_KEY.encode()
        if len(key) != 32:
            # Pad or truncate to 32 bytes for AES-256
            key = key[:32].ljust(32, b'\0')

        # Generate Fernet key from AES key
        fernet_key = base64.urlsafe_b64encode(key)
        self.cipher = Fernet(fernet_key)

    def encrypt(self, data: str) -> str:
        """Encrypt sensitive data"""
        return self.cipher.encrypt(data.encode()).decode()

    def decrypt(self, encrypted_data: str) -> str:
        """Decrypt sensitive data"""
        return self.cipher.decrypt(encrypted_data.encode()).decode()


class PlatformOAuthHandler:
    """OAuth handler for different social media platforms"""

    def __init__(self, platform: SocialPlatform):
        self.platform = platform
        self.client_id = getattr(settings, platform.client_id_key, "")
        self.client_secret = getattr(settings, platform.client_secret_key, "")
        self.redirect_uri = getattr(settings, platform.redirect_uri_key, "")

    async def get_authorization_url(self, state: str) -> str:
        """Generate OAuth authorization URL"""
        try:
            client = AsyncOAuth2Client(
                client_id=self.client_id,
                redirect_uri=self.redirect_uri
            )

            # Platform-specific scopes
            scopes = self._get_platform_scopes()

            authorization_url, state = client.create_authorization_url(
                self.platform.oauth_base_url,
                state=state,
                scope=scopes
            )

            return authorization_url

        except Exception as e:
            logger.error(
                "Failed to generate authorization URL",
                platform=self.platform.name,
                error=str(e)
            )
            raise

    def _get_platform_scopes(self) -> List[str]:
        """Get required scopes for each platform"""
        scope_mapping = {
            "instagram": [
                "instagram_basic",
                "instagram_content_publish",
                "pages_show_list",
                "pages_read_engagement"
            ],
            "facebook": [
                "pages_manage_posts",
                "pages_read_engagement",
                "ads_management",
                "business_management"
            ],
            "tiktok": [
                "user.info.basic",
                "video.list",
                "video.publish",
                "video.upload"
            ],
            "linkedin": [
                "r_liteprofile",
                "r_emailaddress",
                "w_member_social",
                "rw_organization_admin"
            ]
        }

        return scope_mapping.get(self.platform.name, [])

    async def exchange_code_for_token(self, code: str, state: str) -> Dict[str, Any]:
        """Exchange authorization code for access token"""
        try:
            client = AsyncOAuth2Client(
                client_id=self.client_id,
                client_secret=self.client_secret,
                redirect_uri=self.redirect_uri
            )

            token_response = await client.fetch_token(
                self.platform.token_url,
                code=code,
                client_secret=self.client_secret
            )

            # Platform-specific token processing
            return await self._process_token_response(token_response)

        except Exception as e:
            logger.error(
                "Token exchange failed",
                platform=self.platform.name,
                error=str(e)
            )
            raise

    async def _process_token_response(self, token_response: Dict[str, Any]) -> Dict[str, Any]:
        """Process platform-specific token response"""
        processed_token = {
            "access_token": token_response.get("access_token"),
            "token_type": token_response.get("token_type", "Bearer"),
            "scope": token_response.get("scope", []),
            "expires_in": token_response.get("expires_in"),
        }

        # Platform-specific processing
        if self.platform.name == "meta" or self.platform.name == "instagram":
            # Meta tokens need to be exchanged for long-lived tokens (60 days)
            processed_token = await self._exchange_for_long_lived_token(processed_token)

        elif self.platform.name == "tiktok":
            # TikTok has 24-hour access tokens and 365-day refresh tokens
            processed_token["refresh_token"] = token_response.get("refresh_token")
            processed_token["refresh_expires_in"] = token_response.get("refresh_expires_in", 31536000)  # 365 days

        elif self.platform.name == "linkedin":
            # LinkedIn tokens are typically 60 days
            processed_token["refresh_token"] = token_response.get("refresh_token")

        return processed_token

    async def _exchange_for_long_lived_token(self, short_token: Dict[str, Any]) -> Dict[str, Any]:
        """Exchange Meta short-lived token for long-lived token (60 days)"""
        try:
            params = {
                "grant_type": "fb_exchange_token",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "fb_exchange_token": short_token["access_token"]
            }

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "https://graph.facebook.com/v18.0/oauth/access_token",
                    params=params
                ) as response:
                    if response.status == 200:
                        long_lived_token = await response.json()
                        return {
                            **short_token,
                            "access_token": long_lived_token["access_token"],
                            "expires_in": long_lived_token.get("expires_in", 5184000)  # 60 days
                        }
                    else:
                        logger.error("Failed to exchange for long-lived token", status=response.status)
                        return short_token

        except Exception as e:
            logger.error("Long-lived token exchange failed", error=str(e))
            return short_token

    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refresh access token using refresh token"""
        try:
            if self.platform.name == "tiktok":
                return await self._refresh_tiktok_token(refresh_token)
            elif self.platform.name == "linkedin":
                return await self._refresh_linkedin_token(refresh_token)
            elif self.platform.name in ["meta", "instagram", "facebook"]:
                # Meta tokens are refreshed by re-exchanging for long-lived tokens
                return await self._refresh_meta_token(refresh_token)
            else:
                raise ValueError(f"Refresh not supported for platform: {self.platform.name}")

        except Exception as e:
            logger.error(
                "Token refresh failed",
                platform=self.platform.name,
                error=str(e)
            )
            raise

    async def _refresh_tiktok_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refresh TikTok access token (daily refresh required)"""
        data = {
            "client_key": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://open-api.tiktok.com/oauth/refresh_token/",
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    return result.get("data", {})
                else:
                    raise Exception(f"TikTok token refresh failed: {response.status}")

    async def _refresh_linkedin_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refresh LinkedIn access token"""
        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://www.linkedin.com/oauth/v2/accessToken",
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"}
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    raise Exception(f"LinkedIn token refresh failed: {response.status}")

    async def _refresh_meta_token(self, current_token: str) -> Dict[str, Any]:
        """Refresh Meta token by extending expiration"""
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "fb_exchange_token": current_token
        }

        async with aiohttp.ClientSession() as session:
            async with session.get(
                "https://graph.facebook.com/v18.0/oauth/access_token",
                params=params
            ) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    raise Exception(f"Meta token refresh failed: {response.status}")


class TokenManagementService:
    """Core Token Management Service"""

    def __init__(self):
        self.encryption = TokenEncryption()
        self.oauth_handlers: Dict[str, PlatformOAuthHandler] = {}

    async def initialize(self, db: AsyncSession):
        """Initialize TMS with platform configurations"""
        try:
            # Load all active platforms
            platforms_result = await db.execute(
                select(SocialPlatform).where(SocialPlatform.is_active == True)
            )
            platforms = platforms_result.scalars().all()

            # Initialize OAuth handlers for each platform
            for platform in platforms:
                self.oauth_handlers[platform.name] = PlatformOAuthHandler(platform)

            logger.info("Token Management Service initialized", platforms=len(platforms))

        except Exception as e:
            logger.error("TMS initialization failed", error=str(e))
            raise

    async def start_oauth_flow(
        self,
        platform_name: str,
        user_id: str,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Start OAuth flow for a platform"""
        try:
            if platform_name not in self.oauth_handlers:
                raise ValueError(f"Unsupported platform: {platform_name}")

            handler = self.oauth_handlers[platform_name]
            state = f"{user_id}:{platform_name}:{datetime.utcnow().timestamp()}"

            authorization_url = await handler.get_authorization_url(state)

            security_logger.log_oauth_exchange(platform_name, user_id, True)

            return {
                "authorization_url": authorization_url,
                "state": state,
                "platform": platform_name
            }

        except Exception as e:
            security_logger.log_oauth_exchange(platform_name, user_id, False)
            logger.error("OAuth flow start failed", platform=platform_name, error=str(e))
            raise

    async def complete_oauth_flow(
        self,
        platform_name: str,
        code: str,
        state: str,
        user_id: str,
        db: AsyncSession
    ) -> Dict[str, Any]:
        """Complete OAuth flow and store encrypted tokens"""
        try:
            if platform_name not in self.oauth_handlers:
                raise ValueError(f"Unsupported platform: {platform_name}")

            handler = self.oauth_handlers[platform_name]

            # Exchange code for token
            token_data = await handler.exchange_code_for_token(code, state)

            # Get platform information
            platform_result = await db.execute(
                select(SocialPlatform).where(SocialPlatform.name == platform_name)
            )
            platform = platform_result.scalar_one()

            # Get or create platform connection
            connection = await self._get_or_create_connection(
                user_id, platform.id, token_data, db
            )

            # Store encrypted token
            await self._store_encrypted_token(connection.id, token_data, db)

            security_logger.log_oauth_exchange(platform_name, user_id, True)

            return {
                "connection_id": str(connection.id),
                "platform": platform_name,
                "status": "connected",
                "expires_at": self._calculate_expiry(token_data.get("expires_in"))
            }

        except Exception as e:
            security_logger.log_oauth_exchange(platform_name, user_id, False)
            logger.error("OAuth completion failed", platform=platform_name, error=str(e))
            raise

    async def _get_or_create_connection(
        self,
        user_id: str,
        platform_id: str,
        token_data: Dict[str, Any],
        db: AsyncSession
    ) -> PlatformConnection:
        """Get existing or create new platform connection"""
        # Try to find existing connection
        connection_result = await db.execute(
            select(PlatformConnection).where(
                PlatformConnection.user_id == user_id,
                PlatformConnection.platform_id == platform_id
            )
        )
        connection = connection_result.scalar_one_or_none()

        if connection:
            # Update existing connection
            connection.connection_status = "connected"
            connection.last_sync_at = datetime.utcnow()
            connection.error_count = 0
            connection.last_error = None
        else:
            # Create new connection
            connection = PlatformConnection(
                user_id=user_id,
                platform_id=platform_id,
                platform_user_id="temp",  # Will be updated after fetching user info
                connection_status="connected",
                granted_scopes=token_data.get("scope", []),
                connected_at=datetime.utcnow()
            )
            db.add(connection)

        await db.commit()
        await db.refresh(connection)
        return connection

    async def _store_encrypted_token(
        self,
        connection_id: str,
        token_data: Dict[str, Any],
        db: AsyncSession
    ):
        """Store encrypted token data"""
        # Deactivate existing tokens
        await db.execute(
            update(PlatformToken)
            .where(PlatformToken.connection_id == connection_id)
            .values(is_active=False)
        )

        # Encrypt sensitive data
        access_token_encrypted = self.encryption.encrypt(token_data["access_token"])
        refresh_token_encrypted = None

        if token_data.get("refresh_token"):
            refresh_token_encrypted = self.encryption.encrypt(token_data["refresh_token"])

        # Calculate expiry times
        expires_at = self._calculate_expiry(token_data.get("expires_in"))
        refresh_expires_at = self._calculate_expiry(token_data.get("refresh_expires_in"))

        # Create new token record
        platform_token = PlatformToken(
            connection_id=connection_id,
            access_token_encrypted=access_token_encrypted,
            refresh_token_encrypted=refresh_token_encrypted,
            token_type=token_data.get("token_type", "Bearer"),
            scope=token_data.get("scope", []),
            expires_in=token_data.get("expires_in"),
            expires_at=expires_at,
            refresh_expires_in=token_data.get("refresh_expires_in"),
            refresh_expires_at=refresh_expires_at,
            platform_token_data=token_data  # Store full response for debugging
        )

        db.add(platform_token)
        await db.commit()

    def _calculate_expiry(self, expires_in: Optional[int]) -> Optional[datetime]:
        """Calculate expiry datetime from seconds"""
        if expires_in is None:
            return None
        return datetime.utcnow() + timedelta(seconds=expires_in)

    async def get_valid_token(
        self,
        connection_id: str,
        db: AsyncSession,
        auto_refresh: bool = True
    ) -> Optional[str]:
        """Get valid access token, refreshing if necessary"""
        try:
            # Get active token
            token_result = await db.execute(
                select(PlatformToken)
                .where(
                    PlatformToken.connection_id == connection_id,
                    PlatformToken.is_active == True
                )
                .order_by(PlatformToken.created_at.desc())
            )
            token = token_result.scalar_one_or_none()

            if not token:
                logger.warning("No active token found", connection_id=connection_id)
                return None

            # Check if token needs refresh
            if auto_refresh and token.needs_refresh:
                refreshed_token = await self._refresh_connection_token(connection_id, db)
                if refreshed_token:
                    return self.encryption.decrypt(refreshed_token.access_token_encrypted)

            # Check if token is expired
            if token.is_token_expired:
                logger.warning("Token expired", connection_id=connection_id)
                return None

            # Return decrypted token
            return self.encryption.decrypt(token.access_token_encrypted)

        except Exception as e:
            logger.error("Failed to get valid token", connection_id=connection_id, error=str(e))
            return None

    async def _refresh_connection_token(
        self,
        connection_id: str,
        db: AsyncSession
    ) -> Optional[PlatformToken]:
        """Refresh token for a connection"""
        try:
            # Get connection and current token
            connection_result = await db.execute(
                select(PlatformConnection, SocialPlatform, PlatformToken)
                .join(SocialPlatform)
                .join(PlatformToken)
                .where(
                    PlatformConnection.id == connection_id,
                    PlatformToken.is_active == True
                )
            )
            result = connection_result.first()

            if not result:
                return None

            connection, platform, current_token = result

            # Get OAuth handler
            if platform.name not in self.oauth_handlers:
                logger.error("No OAuth handler for platform", platform=platform.name)
                return None

            handler = self.oauth_handlers[platform.name]

            # Decrypt refresh token
            if not current_token.refresh_token_encrypted:
                logger.warning("No refresh token available", connection_id=connection_id)
                return None

            refresh_token = self.encryption.decrypt(current_token.refresh_token_encrypted)

            # Refresh the token
            new_token_data = await handler.refresh_token(refresh_token)

            # Store new token
            await self._store_encrypted_token(connection_id, new_token_data, db)

            # Get the new token
            new_token_result = await db.execute(
                select(PlatformToken)
                .where(
                    PlatformToken.connection_id == connection_id,
                    PlatformToken.is_active == True
                )
                .order_by(PlatformToken.created_at.desc())
            )

            return new_token_result.scalar_one_or_none()

        except Exception as e:
            logger.error("Token refresh failed", connection_id=connection_id, error=str(e))
            return None

    async def schedule_token_refresh(self):
        """Background task to proactively refresh tokens"""
        logger.info("Starting token refresh scheduler")

        while True:
            try:
                async with get_db_session() as db:
                    # Find tokens that need refresh (expire within 1 hour)
                    threshold = datetime.utcnow() + timedelta(hours=1)

                    tokens_result = await db.execute(
                        select(PlatformToken, PlatformConnection)
                        .join(PlatformConnection)
                        .where(
                            PlatformToken.is_active == True,
                            PlatformToken.expires_at <= threshold,
                            PlatformToken.refresh_token_encrypted.isnot(None)
                        )
                    )

                    tokens_to_refresh = tokens_result.all()

                    logger.info("Found tokens to refresh", count=len(tokens_to_refresh))

                    # Refresh each token
                    for token, connection in tokens_to_refresh:
                        try:
                            await self._refresh_connection_token(str(connection.id), db)
                            logger.info("Token refreshed", connection_id=str(connection.id))
                        except Exception as e:
                            logger.error(
                                "Individual token refresh failed",
                                connection_id=str(connection.id),
                                error=str(e)
                            )

                # Sleep for 30 minutes before next check
                await asyncio.sleep(1800)

            except Exception as e:
                logger.error("Token refresh scheduler error", error=str(e))
                await asyncio.sleep(300)  # Sleep 5 minutes on error