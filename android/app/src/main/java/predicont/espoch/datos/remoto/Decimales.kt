package predicont.espoch.datos.remoto

import java.math.BigDecimal
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

/** Un monto, un porcentaje o un coeficiente, con todos los decimales que envía la API. */
typealias Decimal = @Serializable(DecimalComoTexto::class) BigDecimal

/** La API envía los decimales como texto ("150016.20"), para que no se pierda ninguno. */
object DecimalComoTexto : KSerializer<BigDecimal> {

    override val descriptor = PrimitiveSerialDescriptor("Decimal", PrimitiveKind.STRING)

    override fun serialize(encoder: Encoder, value: BigDecimal) = encoder.encodeString(value.toPlainString())

    override fun deserialize(decoder: Decoder): BigDecimal {
        val texto = decoder.decodeString()
        return texto.toBigDecimalOrNull() ?: throw SerializationException("No es un número: $texto")
    }
}
