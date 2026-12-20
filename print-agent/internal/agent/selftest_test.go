package agent

import (
	"context"
	"errors"
	"strings"
	"testing"
	"time"
)

type fakeIdentity struct {
	who *WhoAmI
	err error
}

func (f fakeIdentity) WhoAmI(context.Context) (*WhoAmI, error) { return f.who, f.err }

func whoAt(t time.Time, codes ...string) *WhoAmI {
	w := &WhoAmI{AgentID: 1, Name: "Counter PC", ServerTime: t.Format(ExpiryLayout)}
	for _, c := range codes {
		w.Printers = append(w.Printers, struct {
			Code         string `json:"code"`
			WindowsQueue string `json:"windows_queue"`
			DPI          int    `json:"dpi"`
			IsActive     bool   `json:"is_active"`
		}{Code: c, WindowsQueue: "ZD220", DPI: 203, IsActive: true})
	}
	return w
}

func failing(checks []Check) []string {
	var bad []string
	for _, c := range checks {
		if !c.OK {
			bad = append(bad, c.Name+": "+c.Detail)
		}
	}
	return bad
}

func runSelfTest(cfg *Config, unlock error, id fakeIdentity, p *fakePrinter) []Check {
	return SelfTest(context.Background(), cfg, func() error { return unlock }, id, p, func() time.Time { return fixedNow })
}

func baseConfig() *Config {
	return &Config{AgentID: 1, Server: "https://x", KeyProtection: "dpapi",
		Printers: []PrinterConfig{{Code: "zebra-1", WindowsQueue: "ZD220", DPI: 203}}}
}

func TestSelfTestPassesWhenEverythingIsRight(t *testing.T) {
	checks := runSelfTest(baseConfig(), nil, fakeIdentity{who: whoAt(fixedNow.Add(5*time.Second), "zebra-1")}, &fakePrinter{})
	if bad := failing(checks); len(bad) != 0 {
		t.Fatalf("unexpected failures: %v", bad)
	}
}

func TestSelfTestExplainsEachProblem(t *testing.T) {
	cases := map[string]struct {
		unlock error
		id     fakeIdentity
		p      *fakePrinter
		want   string
	}{
		"key will not unlock":  {errors.New("wrong account"), fakeIdentity{}, &fakePrinter{}, "private key unlocks"},
		"revoked or clock":     {nil, fakeIdentity{err: &APIError{Status: 403, Detail: "Unknown or revoked agent."}}, &fakePrinter{}, "revoked, or the PC clock"},
		"server down":          {nil, fakeIdentity{err: errors.New("no route to host")}, &fakePrinter{}, "server reachable"},
		"clock far off":        {nil, fakeIdentity{who: whoAt(fixedNow.Add(-20*time.Minute), "zebra-1")}, &fakePrinter{}, "PC clock differs"},
		"printer not assigned": {nil, fakeIdentity{who: whoAt(fixedNow)}, &fakePrinter{}, "not assigned to this agent"},
		"queue cannot open":    {nil, fakeIdentity{who: whoAt(fixedNow, "zebra-1")}, &fakePrinter{fail: errors.New("no such printer")}, "no such printer"},
		"server expects more":  {nil, fakeIdentity{who: whoAt(fixedNow, "zebra-1", "zebra-2")}, &fakePrinter{}, "not in this PC's config"},
	}
	for name, c := range cases {
		t.Run(name, func(t *testing.T) {
			bad := strings.Join(failing(runSelfTest(baseConfig(), c.unlock, c.id, c.p)), " | ")
			if !strings.Contains(bad, c.want) {
				t.Fatalf("want a failure mentioning %q, got: %s", c.want, bad)
			}
		})
	}
}

func TestSelfTestNeverPrints(t *testing.T) {
	p := &fakePrinter{}
	runSelfTest(baseConfig(), nil, fakeIdentity{who: whoAt(fixedNow, "zebra-1")}, p)
	if len(p.printed) != 0 {
		t.Fatal("selftest must not print")
	}
}
