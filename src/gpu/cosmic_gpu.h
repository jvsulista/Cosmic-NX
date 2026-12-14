#pragma once
#include <functional>
#include <memory>
#include <span>
#include <rex/system/interfaces/graphics.h>
#include <rex/x360/shader_entry.h>
namespace cosmic {
// The resolver owns the translated shader entries for the entire GPU lifetime.
// Input is exact guest microcode in native byte order; nullptr means unsupported.
using ShaderResolver = std::function<const rex::x360::EntradaShader*(bool, std::span<const uint32_t>)>;
std::unique_ptr<rex::system::IGraphicsSystem> CreateGpu(ShaderResolver resolver = {});
}
