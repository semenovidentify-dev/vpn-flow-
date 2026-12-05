//go:build !darwin || !cgo

package main
import "errors"
type systemVault struct{}
func(systemVault) Load(string)([]byte,error){return nil,errors.New("Keychain unavailable")}
func(systemVault) Save(string,[]byte)error{return errors.New("Keychain unavailable")}
func(systemVault) Delete(string)error{return errors.New("Keychain unavailable")}
