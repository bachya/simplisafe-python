"""Define tests for v3 Sensor objects."""

from typing import cast

import aiohttp
import pytest
from aresponses import ResponsesMockServer

from simplipy import API
from simplipy.device import DeviceTypes
from simplipy.device.sensor.v3 import SensorV3
from tests.common import TEST_AUTHORIZATION_CODE, TEST_CODE_VERIFIER, TEST_SYSTEM_ID


@pytest.mark.asyncio
async def test_properties_v3(
    aresponses: ResponsesMockServer,
    authenticated_simplisafe_server_v3: ResponsesMockServer,
) -> None:
    """Test that v3 sensor properties are created properly."""
    async with authenticated_simplisafe_server_v3, aiohttp.ClientSession() as session:
        simplisafe = await API.async_from_auth(
            TEST_AUTHORIZATION_CODE, TEST_CODE_VERIFIER, session=session
        )
        systems = await simplisafe.async_get_systems()
        system = systems[TEST_SYSTEM_ID]

        entry_sensor: SensorV3 = cast(SensorV3, system.sensors["825"])
        assert not entry_sensor.error
        assert not entry_sensor.low_battery
        assert not entry_sensor.offline
        assert not entry_sensor.settings["instantTrigger"]
        assert not entry_sensor.trigger_instantly
        assert not entry_sensor.triggered

        siren: SensorV3 = cast(SensorV3, system.sensors["236"])
        assert not siren.triggered

        temperature_sensor: SensorV3 = cast(SensorV3, system.sensors["320"])
        assert temperature_sensor.temperature == 67

        # Ensure that attempting to access the temperature attribute of a
        # non-temperature sensor throws an error:
        with pytest.raises(AttributeError):
            assert siren.temperature == 42

    aresponses.assert_plan_strictly_followed()


@pytest.mark.asyncio
async def test_properties_v3_missing_fields_return_defaults(
    aresponses: ResponsesMockServer,
    authenticated_simplisafe_server_v3: ResponsesMockServer,
) -> None:
    """Test that V3 properties return safe defaults when API fields are absent.

    Regression test for home-assistant/core#172599.
    """
    async with authenticated_simplisafe_server_v3, aiohttp.ClientSession() as session:
        simplisafe = await API.async_from_auth(
            TEST_AUTHORIZATION_CODE, TEST_CODE_VERIFIER, session=session
        )
        systems = await simplisafe.async_get_systems()
        system = systems[TEST_SYSTEM_ID]
        sensor: SensorV3 = cast(SensorV3, system.sensors["825"])

        # Remove optional nested fields to simulate a sparse API response
        system.sensor_data["825"].pop("status", None)
        system.sensor_data["825"].pop("flags", None)
        system.sensor_data["825"].pop("setting", None)

        assert not sensor.error
        assert not sensor.low_battery
        assert not sensor.offline
        assert sensor.settings == {}

    aresponses.assert_plan_strictly_followed()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "smoke_triggered,co_triggered",
    [(False, False), (True, False), (False, True)],
)
async def test_smoke_and_carbon_monoxide_listener(
    aresponses: ResponsesMockServer,
    authenticated_simplisafe_server_v3: ResponsesMockServer,
    smoke_triggered: bool,
    co_triggered: bool,
) -> None:
    """Test that a smoke/CO listener (type 24) is recognized and can trigger."""
    async with authenticated_simplisafe_server_v3, aiohttp.ClientSession() as session:
        simplisafe = await API.async_from_auth(
            TEST_AUTHORIZATION_CODE, TEST_CODE_VERIFIER, session=session
        )
        systems = await simplisafe.async_get_systems()
        system = systems[TEST_SYSTEM_ID]

        system.sensor_data["listener"] = {
            "serial": "listener",
            "type": 24,
            "name": "Living Room",
            "setting": {},
            "status": {
                "smokeTriggered": smoke_triggered,
                "coTriggered": co_triggered,
            },
            "flags": {"offline": False, "lowBattery": False},
        }
        system.generate_device_objects()

        listener = cast(SensorV3, system.sensors["listener"])
        assert listener.type == DeviceTypes.SMOKE_AND_CARBON_MONOXIDE_LISTENER
        assert listener.triggered is (smoke_triggered or co_triggered)

    aresponses.assert_plan_strictly_followed()
