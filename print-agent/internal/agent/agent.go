package agent

import (
	"context"
	"crypto/ed25519"
	"errors"
	"log"
	"math/rand"
	"time"
)

// maxErrorLength matches the server's limit on a reported error.
const maxErrorLength = 255

// Server is what the agent needs from the network side (a *Client, or a fake in tests).
type Server interface {
	Poll(ctx context.Context) ([]Task, error)
	SendReport(ctx context.Context, r Report) error
}

// Agent applies every check to each order before it prints.
type Agent struct {
	Config    *Config
	ServerKey ed25519.PublicKey
	Server    Server
	Store     *Store
	Printer   Printer
	Log       *log.Logger
	Now       func() time.Time
}

func trim(s string) string {
	if len(s) > maxErrorLength {
		return s[:maxErrorLength]
	}
	return s
}

// Handle decides what to do with one order. It returns nil only after a successful print.
// Every refusal happens *before* anything is sent to the printer.
func (a *Agent) Handle(t Task) error {
	if a.Store.HasSeen(t.TaskID) {
		return nil // already handled; the server will not send it again, and a report may be pending
	}
	refusal := a.check(t)
	if refusal != nil {
		if err := a.Store.MarkSeen(t.TaskID); err != nil {
			return err
		}
		a.Log.Printf("order %d refused: %s", t.TaskID, refusal)
		return a.Store.AddReport(Report{TaskID: t.TaskID, Outcome: "failed", Error: trim("Refused by agent: " + refusal.Error())})
	}
	// Written to disk before the printer is touched, so a crash can never cause a second print.
	if err := a.Store.Begin(t.TaskID); err != nil {
		return err
	}
	if err := a.Printer.Print(t.WindowsQueue, []byte(t.ZPL)); err != nil {
		a.Log.Printf("order %d failed to print: %v", t.TaskID, err)
		return a.Store.Finish(t.TaskID, "failed", trim("Printer error: "+err.Error()))
	}
	a.Log.Printf("order %d printed on %s", t.TaskID, t.PrinterCode)
	return a.Store.Finish(t.TaskID, "printed", "")
}

func (a *Agent) check(t Task) error {
	if err := VerifyTask(a.ServerKey, t, a.Now()); err != nil {
		return err
	}
	p := a.Config.Printer(t.PrinterCode)
	switch {
	case p == nil:
		return refuse("printer %q is not set up on this PC", t.PrinterCode)
	case p.WindowsQueue != t.WindowsQueue:
		return refuse("order names printer queue %q but this PC uses %q", t.WindowsQueue, p.WindowsQueue)
	case p.DPI != t.DPI:
		return refuse("order is for %d dpi but this printer is set to %d dpi", t.DPI, p.DPI)
	}
	if bad := FindDisallowed(t.ZPL); len(bad) > 0 {
		return refuse("script contains commands that are not allowed: %v", bad)
	}
	return nil
}

// flush sends every report the server has not acknowledged. A conflict (409) or other 4xx means
// the server will never take it, so it is dropped; a network error keeps it for the next round.
func (a *Agent) flush(ctx context.Context) {
	for _, r := range a.Store.Pending() {
		err := a.Server.SendReport(ctx, r)
		var api *APIError
		switch {
		case err == nil:
		case errors.As(err, &api) && api.Status >= 400 && api.Status < 500 && api.Status != 429 && api.Status != 403:
			a.Log.Printf("report for order %d not accepted (%d); dropped", r.TaskID, api.Status)
		default:
			a.Log.Printf("report for order %d not sent yet: %v", r.TaskID, err)
			continue
		}
		if err := a.Store.Acknowledged(r.TaskID); err != nil {
			a.Log.Printf("cannot update state: %v", err)
		}
	}
}

// RunOnce does one round: report, poll, print, report again.
func (a *Agent) RunOnce(ctx context.Context) error {
	a.flush(ctx)
	tasks, err := a.Server.Poll(ctx)
	if err != nil {
		return err
	}
	for _, t := range tasks {
		if err := a.Handle(t); err != nil {
			a.Log.Printf("order %d: cannot record state: %v", t.TaskID, err)
		}
	}
	a.flush(ctx)
	return nil
}

// Run loops until the context ends. Interrupted orders from a previous run are reported first.
func (a *Agent) Run(ctx context.Context) error {
	if ids, err := a.Store.RecoverInterrupted(); err != nil {
		return err
	} else if len(ids) > 0 {
		a.Log.Printf("orders interrupted by the last stop, reported as failed: %v", ids)
	}
	wait := time.Duration(a.Config.PollSeconds) * time.Second
	delay := wait
	for {
		if err := a.RunOnce(ctx); err != nil {
			a.Log.Printf("poll failed: %v", err)
			if delay *= 2; delay > time.Minute {
				delay = time.Minute
			}
			var api *APIError
			if errors.As(err, &api) && api.Status == 403 {
				a.Log.Printf("the server refused this agent: revoked, or the PC clock is wrong")
			}
		} else {
			delay = wait
		}
		jitter := time.Duration(rand.Int63n(int64(time.Second)))
		select {
		case <-ctx.Done():
			return nil
		case <-time.After(delay + jitter):
		}
	}
}
