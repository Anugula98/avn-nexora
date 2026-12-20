// Package agent is the AVN Nexora label print agent. It asks the server for signed print orders,
// checks every one, prints it to a local Windows printer and reports the result.
//
// Protocol: docs/abms/print_agent_protocol.md. Keep this file byte-for-byte compatible with
// backend/labelprint/security.py; testdata/vectors.json is generated from the server code.
package agent

import (
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"strconv"
	"strings"
	"time"
)

const (
	requestTag = "avn-agent-v1"
	taskTag    = "avn-print-v1"
	// ExpiryLayout is how the server writes expires_at (UTC).
	ExpiryLayout = "2006-01-02T15:04:05Z"
)

// Task is one print order as the server sends it.
type Task struct {
	TaskID       int64  `json:"task_id"`
	PrinterCode  string `json:"printer_code"`
	WindowsQueue string `json:"windows_queue"`
	DPI          int    `json:"dpi"`
	ExpiresAt    string `json:"expires_at"`
	ZPL          string `json:"zpl"`
	ZPLSHA256    string `json:"zpl_sha256"`
	Signature    string `json:"signature"`
}

// SHA256Hex returns the lower-case hex SHA-256 of data.
func SHA256Hex(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}

// RequestMessage is what the agent signs for every request.
func RequestMessage(method, fullPath, timestamp, nonce string, body []byte) []byte {
	return []byte(strings.Join([]string{
		requestTag, strings.ToUpper(method), fullPath, timestamp, nonce, SHA256Hex(body),
	}, "\n"))
}

// TaskMessage is what the server signs for every print order.
func TaskMessage(t Task) []byte {
	return []byte(strings.Join([]string{
		taskTag, strconv.FormatInt(t.TaskID, 10), t.PrinterCode, t.WindowsQueue,
		strconv.Itoa(t.DPI), t.ExpiresAt, t.ZPLSHA256,
	}, "\n"))
}

// SignRequest returns the base64 signature for a request.
func SignRequest(key ed25519.PrivateKey, method, fullPath, timestamp, nonce string, body []byte) string {
	return base64.StdEncoding.EncodeToString(
		ed25519.Sign(key, RequestMessage(method, fullPath, timestamp, nonce, body)))
}

// Refusal is returned when an order must not be printed. Its text is safe to send to the server.
type Refusal struct{ Reason string }

func (r *Refusal) Error() string { return r.Reason }

func refuse(format string, args ...any) error {
	return &Refusal{Reason: fmt.Sprintf(format, args...)}
}

// VerifyTask checks the parts of an order that need no local state: the script's hash, the
// server's signature and the expiry. (Seen-ids, printer and allow-list checks are in the agent.)
func VerifyTask(serverKey ed25519.PublicKey, t Task, now time.Time) error {
	if SHA256Hex([]byte(t.ZPL)) != t.ZPLSHA256 {
		return refuse("script does not match its hash")
	}
	sig, err := base64.StdEncoding.DecodeString(t.Signature)
	if err != nil || len(sig) != ed25519.SignatureSize {
		return refuse("bad signature encoding")
	}
	if !ed25519.Verify(serverKey, TaskMessage(t), sig) {
		return refuse("signature is not valid for this order")
	}
	expires, err := time.Parse(ExpiryLayout, t.ExpiresAt)
	if err != nil {
		return refuse("bad expiry")
	}
	if !now.Before(expires) {
		return refuse("order expired at %s", t.ExpiresAt)
	}
	return nil
}

// ParseServerKey decodes the pinned server public key.
func ParseServerKey(b64 string) (ed25519.PublicKey, error) {
	raw, err := base64.StdEncoding.DecodeString(b64)
	if err != nil || len(raw) != ed25519.PublicKeySize {
		return nil, errors.New("server public key must be 32 bytes in base64")
	}
	return ed25519.PublicKey(raw), nil
}
