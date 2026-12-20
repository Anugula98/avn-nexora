package agent

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"
	"time"
)

const (
	basePath     = "/api/v1/labelprint/agent/"
	maxBodyBytes = 16 << 20
)

// Client makes signed requests to the server.
type Client struct {
	Server  string
	AgentID int64
	Key     ed25519.PrivateKey
	HTTP    *http.Client
	Now     func() time.Time
}

// NewClient builds a client with sane timeouts.
func NewClient(server string, agentID int64, key ed25519.PrivateKey) *Client {
	return &Client{
		Server: server, AgentID: agentID, Key: key, Now: time.Now,
		HTTP: &http.Client{Timeout: 30 * time.Second},
	}
}

// APIError is a non-2xx answer from the server.
type APIError struct {
	Status int
	Detail string
}

func (e *APIError) Error() string { return fmt.Sprintf("server answered %d: %s", e.Status, e.Detail) }

func nonce() (string, error) {
	raw := make([]byte, 18)
	if _, err := rand.Read(raw); err != nil {
		return "", err
	}
	return base64.RawURLEncoding.EncodeToString(raw), nil
}

func (c *Client) do(ctx context.Context, method, path string, payload any, out any) error {
	var body []byte
	if payload != nil {
		var err error
		if body, err = json.Marshal(payload); err != nil {
			return err
		}
	}
	n, err := nonce()
	if err != nil {
		return err
	}
	ts := strconv.FormatInt(c.Now().Unix(), 10)
	req, err := http.NewRequestWithContext(ctx, method, c.Server+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	req.Header.Set("X-Agent-Id", strconv.FormatInt(c.AgentID, 10))
	req.Header.Set("X-Agent-Timestamp", ts)
	req.Header.Set("X-Agent-Nonce", n)
	req.Header.Set("X-Agent-Signature", SignRequest(c.Key, method, req.URL.RequestURI(), ts, n, body))
	if payload != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	resp, err := c.HTTP.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, maxBodyBytes))
	if err != nil {
		return err
	}
	if resp.StatusCode/100 != 2 {
		var e struct {
			Detail string `json:"detail"`
		}
		_ = json.Unmarshal(raw, &e)
		return &APIError{Status: resp.StatusCode, Detail: e.Detail}
	}
	if out == nil {
		return nil
	}
	return json.Unmarshal(raw, out)
}

// Poll asks for waiting orders. The server marks them sent and never sends them again.
func (c *Client) Poll(ctx context.Context) ([]Task, error) {
	var tasks []Task
	err := c.do(ctx, http.MethodGet, basePath+"tasks/", nil, &tasks)
	return tasks, err
}

// SendReport tells the server how an order ended.
func (c *Client) SendReport(ctx context.Context, r Report) error {
	body := map[string]string{"outcome": r.Outcome, "error": r.Error}
	return c.do(ctx, http.MethodPost, fmt.Sprintf("%stasks/%d/result/", basePath, r.TaskID), body, nil)
}

// EnrolResult is the server's answer to a first-time enrolment.
type EnrolResult struct {
	AgentID         int64  `json:"agent_id"`
	ServerPublicKey string `json:"server_public_key"`
	PollSeconds     int    `json:"poll_seconds"`
}

// Enrol trades the one-time code for an agent identity. It is the only unsigned request.
func Enrol(ctx context.Context, httpc *http.Client, server, code, publicKey, version string) (*EnrolResult, error) {
	payload, _ := json.Marshal(map[string]string{"code": code, "public_key": publicKey, "version": version})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, server+basePath+"enrol/", bytes.NewReader(payload))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := httpc.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, maxBodyBytes))
	if resp.StatusCode != http.StatusCreated {
		var e struct {
			Detail string `json:"detail"`
		}
		_ = json.Unmarshal(raw, &e)
		return nil, &APIError{Status: resp.StatusCode, Detail: e.Detail}
	}
	var res EnrolResult
	if err := json.Unmarshal(raw, &res); err != nil {
		return nil, err
	}
	return &res, nil
}

// WhoAmI is the server's read-only answer used by selftest.
type WhoAmI struct {
	AgentID    int64  `json:"agent_id"`
	Name       string `json:"name"`
	ServerTime string `json:"server_time"`
	Printers   []struct {
		Code         string `json:"code"`
		WindowsQueue string `json:"windows_queue"`
		DPI          int    `json:"dpi"`
		IsActive     bool   `json:"is_active"`
	} `json:"printers"`
}

// WhoAmI checks the signature and the clock. It takes no work from the queue.
func (c *Client) WhoAmI(ctx context.Context) (*WhoAmI, error) {
	var w WhoAmI
	if err := c.do(ctx, http.MethodGet, basePath+"whoami/", nil, &w); err != nil {
		return nil, err
	}
	return &w, nil
}
