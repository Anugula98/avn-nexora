package agent

import (
	"crypto/ed25519"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"strings"
)

// PrinterConfig is one printer this agent may print to. An order for any other printer, or with a
// different Windows queue or resolution, is refused.
type PrinterConfig struct {
	Code         string `json:"code"`
	WindowsQueue string `json:"windows_queue"`
	DPI          int    `json:"dpi"`
}

// Config is everything the agent keeps on disk about itself.
type Config struct {
	Server          string          `json:"server"`
	AgentID         int64           `json:"agent_id"`
	ServerPublicKey string          `json:"server_public_key"`
	PollSeconds     int             `json:"poll_seconds"`
	KeyProtection   string          `json:"key_protection"` // "dpapi" or "none"
	PrivateKey      string          `json:"private_key"`    // base64 of the protected 32-byte seed
	Printers        []PrinterConfig `json:"printers"`
}

// Paths are the files under the agent's data directory.
type Paths struct{ Dir string }

func (p Paths) Config() string { return filepath.Join(p.Dir, "config.json") }
func (p Paths) State() string  { return filepath.Join(p.Dir, "state.json") }

// ValidateServerURL requires https, except for a local test server.
func ValidateServerURL(raw string) (string, error) {
	u, err := url.Parse(raw)
	if err != nil || u.Host == "" {
		return "", errors.New("server must be a full URL such as https://example.com")
	}
	host := u.Hostname()
	local := host == "localhost" || host == "127.0.0.1" || host == "::1"
	if u.Scheme != "https" && !(u.Scheme == "http" && local) {
		return "", errors.New("server must use https (http is allowed only for localhost)")
	}
	return strings.TrimRight(u.Scheme+"://"+u.Host, "/"), nil
}

// LoadConfig reads and checks config.json.
func LoadConfig(p Paths) (*Config, error) {
	raw, err := os.ReadFile(p.Config())
	if err != nil {
		return nil, fmt.Errorf("not enrolled yet? %w", err)
	}
	var c Config
	if err := json.Unmarshal(raw, &c); err != nil {
		return nil, fmt.Errorf("config is damaged: %w", err)
	}
	if _, err := ValidateServerURL(c.Server); err != nil {
		return nil, err
	}
	if _, err := ParseServerKey(c.ServerPublicKey); err != nil {
		return nil, err
	}
	if c.AgentID < 1 || c.PrivateKey == "" {
		return nil, errors.New("config is incomplete: enrol again")
	}
	if c.PollSeconds < 1 {
		c.PollSeconds = 5
	}
	return &c, nil
}

// Save writes config.json readable only by the current user.
func (c *Config) Save(p Paths) error {
	if err := os.MkdirAll(p.Dir, 0o700); err != nil {
		return err
	}
	raw, err := json.MarshalIndent(c, "", "  ")
	if err != nil {
		return err
	}
	tmp := p.Config() + ".tmp"
	if err := os.WriteFile(tmp, raw, 0o600); err != nil {
		return err
	}
	return os.Rename(tmp, p.Config())
}

// Printer finds the configured printer for an order, or nil.
func (c *Config) Printer(code string) *PrinterConfig {
	for i := range c.Printers {
		if c.Printers[i].Code == code {
			return &c.Printers[i]
		}
	}
	return nil
}

// SeedFromConfig unprotects the private key and rebuilds the signing key.
func (c *Config) SigningKey() (ed25519.PrivateKey, error) {
	blob, err := base64.StdEncoding.DecodeString(c.PrivateKey)
	if err != nil {
		return nil, errors.New("private key is damaged")
	}
	seed, err := Unprotect(c.KeyProtection, blob)
	if err != nil {
		return nil, fmt.Errorf("cannot unlock the private key (run as the account that enrolled): %w", err)
	}
	if len(seed) != ed25519.SeedSize {
		return nil, errors.New("private key has the wrong size")
	}
	return ed25519.NewKeyFromSeed(seed), nil
}
