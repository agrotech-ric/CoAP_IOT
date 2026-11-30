package middlewares

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/golang-jwt/jwt/v4"
)

func TestJWTVerification(t *testing.T) {
	secret := "test-only-independent-jwt-signing-key-1234567890"
	t.Setenv("JWT_SECRET", secret)
	gin.SetMode(gin.TestMode)
	router := gin.New()
	router.GET("/private", AuthMiddleware(), func(c *gin.Context) { c.Status(http.StatusNoContent) })
	cases := []struct {
		name     string
		method   jwt.SigningMethod
		claims   jwt.MapClaims
		key      string
		expected int
	}{
		{"valid", jwt.SigningMethodHS256, jwt.MapClaims{"userID": "u", "role": "user", "exp": time.Now().Add(time.Hour).Unix()}, secret, 204},
		{"expired", jwt.SigningMethodHS256, jwt.MapClaims{"userID": "u", "role": "user", "exp": 1}, secret, 401},
		{"missing expiry", jwt.SigningMethodHS256, jwt.MapClaims{"userID": "u", "role": "user"}, secret, 401},
		{"wrong key", jwt.SigningMethodHS256, jwt.MapClaims{"userID": "u", "role": "user", "exp": time.Now().Add(time.Hour).Unix()}, "wrong-key", 401},
		{"wrong algorithm", jwt.SigningMethodHS384, jwt.MapClaims{"userID": "u", "role": "user", "exp": time.Now().Add(time.Hour).Unix()}, secret, 401},
		{"missing identity", jwt.SigningMethodHS256, jwt.MapClaims{"role": "user", "exp": time.Now().Add(time.Hour).Unix()}, secret, 401},
	}
	for _, test := range cases {
		t.Run(test.name, func(t *testing.T) {
			token, err := jwt.NewWithClaims(test.method, test.claims).SignedString([]byte(test.key))
			if err != nil {
				t.Fatal(err)
			}
			request := httptest.NewRequest("GET", "/private", nil)
			request.Header.Set("Authorization", "Bearer "+token)
			recorder := httptest.NewRecorder()
			router.ServeHTTP(recorder, request)
			if recorder.Code != test.expected {
				t.Fatalf("got %d, want %d", recorder.Code, test.expected)
			}
		})
	}
}
