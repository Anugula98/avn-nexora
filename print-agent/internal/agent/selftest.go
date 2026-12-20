package agent

import (
	"context"
	"errors"
	"fmt"
	"time"
)

// Identity is the part of the server an agent self-test needs.
type Identity interface {
	WhoAmI(ctx context.Context) (*WhoAmI, error)
}

// Check is one line of the self-test result.
type Check struct {
	Name   string
	OK     bool
	Detail string
}

// MaxClockSkew is how far the PC clock may differ from the server before the test fails. The
// server refuses requests more than 5 minutes off, so a smaller margin leaves room to spare.
const MaxClockSkew = 2 * time.Minute

// SelfTest checks everything that can go wrong on a new PC without printing or taking any order:
// the saved key unlocks, the server accepts this agent's signature, the PC clock is right, the
// configured printers exist on both sides and each Windows queue can be opened.
func SelfTest(ctx context.Context, cfg *Config, unlock func() error, server Identity, printer Printer, now func() time.Time) []Check {
	var out []Check
	add := func(name string, err error, okDetail string) bool {
		c := Check{Name: name, OK: err == nil, Detail: okDetail}
		if err != nil {
			c.Detail = err.Error()
		}
		out = append(out, c)
		return err == nil
	}
	add("configuration loaded", nil, fmt.Sprintf("agent %d, server %s", cfg.AgentID, cfg.Server))
	if !add("private key unlocks", unlock(), "key protection: "+cfg.KeyProtection) {
		return out
	}
	who, err := server.WhoAmI(ctx)
	var api *APIError
	switch {
	case errors.As(err, &api) && api.Status == 403:
		add("server accepts this agent", fmt.Errorf("refused (%s): the agent was revoked, or the PC clock is more than 5 minutes wrong", api.Detail), "")
		return out
	case err != nil:
		add("server reachable", err, "")
		return out
	}
	add("server accepts this agent", nil, fmt.Sprintf("signed in as %q", who.Name))
	if server, perr := time.Parse(ExpiryLayout, who.ServerTime); perr != nil {
		add("PC clock", fmt.Errorf("cannot read the server time %q", who.ServerTime), "")
	} else {
		skew := now().Sub(server)
		if skew < 0 {
			skew = -skew
		}
		var clockErr error
		if skew > MaxClockSkew {
			clockErr = fmt.Errorf("PC clock differs from the server by %s: fix the time or orders will be refused", skew.Round(time.Second))
		}
		add("PC clock", clockErr, fmt.Sprintf("within %s of the server", skew.Round(time.Second)))
	}
	onServer := map[string]bool{}
	for _, p := range who.Printers {
		onServer[p.Code] = true
	}
	for _, p := range cfg.Printers {
		var perr error
		if !onServer[p.Code] {
			perr = fmt.Errorf("printer %q is set up here but not assigned to this agent on the server", p.Code)
		}
		add("printer "+p.Code+" on the server", perr, "assigned to this agent")
		add("printer "+p.Code+" queue "+fmt.Sprintf("%q", p.WindowsQueue), printer.Check(p.WindowsQueue), "can be opened (nothing was printed)")
	}
	for _, p := range who.Printers {
		if cfg.Printer(p.Code) == nil {
			add("printer "+p.Code+" set up on this PC", fmt.Errorf("the server expects it but it is not in this PC's config: orders for it will be refused"), "")
		}
	}
	return out
}
