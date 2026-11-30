package config

import (
	"os"
	"strings"
)

// JWTSecret is shared only with services that verify MicroTrack tokens.
func JWTSecret() []byte {
	secret := strings.TrimSpace(os.Getenv("JWT_SECRET"))
	if len(secret) < 32 {
		panic("JWT_SECRET must be configured with at least 32 characters")
	}
	return []byte(secret)
}
