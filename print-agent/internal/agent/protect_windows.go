//go:build windows

package agent

import (
	"errors"
	"syscall"
	"unsafe"
)

// The private key is protected with Windows DPAPI: only the same Windows account on the same PC
// can read it back. Not run in the Linux test setup (see print-agent/README.md).

var (
	crypt32              = syscall.NewLazyDLL("crypt32.dll")
	kernel32             = syscall.NewLazyDLL("kernel32.dll")
	procProtectData      = crypt32.NewProc("CryptProtectData")
	procUnprotectData    = crypt32.NewProc("CryptUnprotectData")
	procLocalFree        = kernel32.NewProc("LocalFree")
	cryptProtectUIForbid = uint32(0x1)
)

type dataBlob struct {
	cbData uint32
	pbData *byte
}

func blobOf(b []byte) dataBlob {
	if len(b) == 0 {
		return dataBlob{}
	}
	return dataBlob{cbData: uint32(len(b)), pbData: &b[0]}
}

func call(proc *syscall.LazyProc, in []byte) ([]byte, error) {
	input, output := blobOf(in), dataBlob{}
	r, _, err := proc.Call(uintptr(unsafe.Pointer(&input)), 0, 0, 0, 0,
		uintptr(cryptProtectUIForbid), uintptr(unsafe.Pointer(&output)))
	if r == 0 {
		return nil, err
	}
	defer procLocalFree.Call(uintptr(unsafe.Pointer(output.pbData)))
	out := make([]byte, output.cbData)
	copy(out, unsafe.Slice(output.pbData, output.cbData))
	return out, nil
}

// DefaultProtection is the key protection to use when enrolling on this OS.
func DefaultProtection(allowUnprotected bool) (string, error) { return "dpapi", nil }

// Protect locks data to the current Windows account.
func Protect(mode string, data []byte) ([]byte, error) {
	if mode != "dpapi" {
		return nil, errors.New("only DPAPI key protection is allowed on Windows")
	}
	return call(procProtectData, data)
}

// Unprotect reverses Protect.
func Unprotect(mode string, data []byte) ([]byte, error) {
	if mode != "dpapi" {
		return nil, errors.New("only DPAPI key protection is allowed on Windows")
	}
	return call(procUnprotectData, data)
}
